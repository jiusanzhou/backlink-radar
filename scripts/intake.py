#!/usr/bin/env python3
"""Strict, offline GitHub issue-form intake for candidates and measured rows.

The issue body is untrusted input. Results contain only normalized hosts,
fixed error codes, and sanitized messages; raw evidence and notes are never
printed or included in automation metadata.

Maintainer examples:

    python3 scripts/intake.py validate --kind candidate --body issue.md \
        --issue 42 --created-at 2026-12-26T00:00:00Z --result result.json
    python3 scripts/intake.py prepare --kind measured --body issue.md \
        --issue 42 --created-at 2026-12-26T00:00:00Z \
        --expected-body-sha256 DIGEST --output-dir bundle --result result.json

No network access or real submission is performed.
"""

from __future__ import annotations

import argparse
import csv
import datetime
import hashlib
import json
import os
import re
import shutil
import stat
import sys
import tempfile
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

import export_site_data as exporter
import render
from radar_utils import field, host_key, text, url_hostname, valid_host, valid_url
from score import audit_scores, score_row
from validate import (
    BL_COLUMNS,
    CAND_COLUMNS,
    ENUMS,
    valid_date,
    validate_files,
    validate_submit_flows,
)

ROOT = Path(__file__).resolve().parent.parent
CANDIDATES = ROOT / "data" / "candidates.csv"
BACKLINKS = ROOT / "data" / "backlinks.csv"

CATEGORIES = {"launch", "directory", "profile", "comment"}
FEES = {"free", "free_upsell", "paid"}
LOGINS = {"none", "email", "account"}
NO_RESPONSE = "_No response_"
COMMENT_MARKER = "<!-- backlink-radar-intake -->"
DECLARATION_COUNT = 3

COMMON_PAYLOAD_PATHS = {
    "README.md",
    "README.zh-CN.md",
    "site/data/radar.json",
    "site/public/backlinks.json",
    "site/public/llms.txt",
    "site/public/agent-protocol.md",
    "site/public/skill/SKILL.md",
}
ALLOWED_PAYLOAD_PATHS = {
    "candidate": COMMON_PAYLOAD_PATHS | {"data/candidates.csv"},
    "measured": COMMON_PAYLOAD_PATHS | {"data/backlinks.csv", "data/candidates.csv"},
}

HEADINGS = {
    "candidate": {
        "host": {"站点域名 / Host", "Host / 域名"},
        "submit_url": {"提交入口 / Submit URL", "Submit URL / 提交入口"},
        "category": {"站点类型 / Category", "Category / 类型"},
        "fee": {"费用 / Fee", "Fee / 费用"},
        "login": {"注册门槛 / Login", "Login / 注册门槛"},
        "evidence": {
            "补充说明 / Additional notes",
            "实测证据 / Measured evidence",
            "Evidence / 实测证据",
        },
        "declaration": {"声明 / Declaration", "Declaration / 声明"},
    },
    "measured": {
        "host": {"站点域名 / Host", "Host / 域名"},
        "target_site": {"目标站点 / Target site", "Target site / 目标站点"},
        "submit_url": {"提交入口 / Submit URL", "Submit URL / 提交入口"},
        "category": {"站点类型 / Category", "Category / 类型"},
        "fee": {"费用 / Fee", "Fee / 费用"},
        "login": {"注册门槛 / Login", "Login / 注册门槛"},
        "status": {"实测状态 / Status", "Status / 实测状态"},
        "rel": {"链接属性 / rel", "rel / 链接属性"},
        "verified_date": {"实测日期 / Verified date", "Verified date / 实测日期"},
        "evidence_url": {"上线证据 URL / Evidence URL", "Evidence URL / 上线证据 URL"},
        "ai_related": {"AI 相关性 / AI related", "AI related / AI 相关性"},
        "notes": {"回执与备注 / Receipt and notes", "Receipt and notes / 回执与备注"},
        "declaration": {"声明 / Declaration", "Declaration / 声明"},
    },
}

MULTILINE_FIELDS = {"evidence", "notes"}


def _error(field_name: str, code: str, message: str) -> dict:
    return {"field": field_name, "code": code, "message": message}


def parse_issue_form(body: str, kind: str) -> tuple[dict, list[dict]]:
    """Parse exact bilingual issue-form headings without echoing values."""
    if kind not in HEADINGS:
        raise ValueError("unknown issue kind")
    aliases = {title: name for name, titles in HEADINGS[kind].items() for title in titles}
    fields = {name: "" for name in HEADINGS[kind]}
    fields["declared"] = False
    errors = []
    current = None
    sections = {}

    for line in body.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        stripped = line.strip()
        if stripped.startswith("### "):
            title = stripped[4:].strip()
            current = title if title in aliases else None
            if current is not None:
                name = aliases[current]
                if name in sections:
                    errors.append(_error(name, "duplicate_heading", "A form section is duplicated / 表单段落重复"))
                    current = None
                else:
                    sections[name] = []
        elif current is not None:
            sections[aliases[current]].append(line)

    for name, lines in sections.items():
        value = "\n".join(lines).strip()
        fields[name] = "" if value == NO_RESPONSE else value

    declaration_lines = sections.get("declaration", [])
    boxes = [line for line in declaration_lines if re.match(r"-\s*\[[ xX]\]", line)]
    fields["declared"] = (
        len(boxes) == DECLARATION_COUNT
        and all(re.match(r"-\s*\[[xX]\]", line) for line in boxes)
    )
    return fields, errors


def parse_issue_body(body: str) -> dict:
    """Backward-compatible candidate parser used by existing maintainer code."""
    fields, _ = parse_issue_form(body, "candidate")
    return fields


def _valid_issue_url(value: str) -> bool:
    if not valid_url(value):
        return False
    try:
        parsed = urlsplit(value)
        return parsed.username is None and parsed.password is None
    except ValueError:
        return False


def _validate_common(fields: dict, kind: str) -> list[dict]:
    errors = []
    for name, value in fields.items():
        if name in {"declared", "declaration"} or name in MULTILINE_FIELDS:
            continue
        if "\n" in value:
            errors.append(_error(name, "multiple_lines", "Use one line for this field / 此字段只能填写一行"))
    if not fields.get("declared"):
        errors.append(_error("declaration", "required", "Complete all declaration checkboxes / 请勾选全部声明"))

    host = norm_host(fields.get("host", ""))
    if not host or not valid_host(host):
        errors.append(_error("host", "invalid", "A valid host is required / 请填写有效域名"))
    for name in ("submit_url", "evidence_url"):
        if name in fields and fields[name] and not _valid_issue_url(fields[name]):
            errors.append(_error(name, "invalid_url", "Use an absolute HTTP(S) URL / 请使用有效的 HTTP(S) URL"))

    if kind == "candidate":
        for name, allowed in (("category", CATEGORIES), ("fee", FEES), ("login", LOGINS)):
            value = fields.get(name, "").lower()
            if value not in allowed | {"unknown"}:
                errors.append(_error(name, "invalid_enum", "Choose one of the listed values / 请选择列表中的值"))
    return errors


def validate_candidate(fields: dict) -> list[dict]:
    return _validate_common(fields, "candidate")


def validate_measured(fields: dict) -> list[dict]:
    errors = _validate_common(fields, "measured")
    for name in ("target_site", "category", "fee", "login", "status", "rel", "verified_date", "ai_related"):
        if not fields.get(name):
            errors.append(_error(name, "required", "This field is required / 此字段必填"))

    target = fields.get("target_site", "")
    if target and not valid_host(target) and not _valid_issue_url(target):
        errors.append(_error("target_site", "invalid", "Use a valid target host or URL / 请填写有效目标站点"))
    for name, allowed in (
        ("category", CATEGORIES),
        ("fee", FEES),
        ("login", LOGINS),
        ("status", ENUMS["status"]),
        ("rel", {"not_measured", "dofollow", "nofollow"}),
        ("ai_related", {"yes", "no"}),
    ):
        value = fields.get(name, "").lower()
        if value and value not in allowed:
            errors.append(_error(name, "invalid_enum", "Choose one of the listed values / 请选择列表中的值"))
    if fields.get("verified_date") and not valid_date(fields["verified_date"]):
        errors.append(_error("verified_date", "invalid_date", "Use ISO YYYY-MM-DD / 请使用 YYYY-MM-DD 日期"))

    status = fields.get("status", "").lower()
    if status == "live":
        if not fields.get("evidence_url"):
            errors.append(_error("evidence_url", "required_live", "Live rows require an evidence URL / live 必须提供证据 URL"))
        if fields.get("rel", "").lower() not in {"dofollow", "nofollow"}:
            errors.append(_error("rel", "required_live", "Live rows require measured rel / live 必须填写实测 rel"))
    if status in {"submitted", "dead"} and not fields.get("notes"):
        message = (
            "Submitted rows require receipt details / submitted 必须提供提交回执或说明"
            if status == "submitted"
            else "Dead rows require the measured reason / dead 必须说明失败原因"
        )
        errors.append(_error("notes", "required_status", message))
    return errors


def norm_host(raw: str) -> str:
    host = text(raw).lower()
    host = re.sub(r"^https?://", "", host)
    host = host.split("/")[0].split(":")[0]
    return host_key(host)


def _read_rows(path: Path, columns: list[str]) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != columns:
            raise ValueError("unexpected CSV header")
        rows = list(reader)
    if any(None in row or any(row.get(column) is None for column in columns) for row in rows):
        raise ValueError("unexpected CSV row shape")
    return rows


def _write_rows(path: Path, columns: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def known_hosts() -> set[str]:
    hosts = set()
    for path in (CANDIDATES, BACKLINKS):
        if path.exists():
            with path.open(newline="", encoding="utf-8") as handle:
                for row in csv.DictReader(handle):
                    normalized = host_key(row.get("host"))
                    if normalized:
                        hosts.add(normalized)
    return hosts


def build_candidate_row(fields: dict, issue_number: int = 0, today=None) -> dict:
    """Build a complete candidate row, including empty probe columns."""
    row = {column: "" for column in CAND_COLUMNS}
    category = field(fields, "category").lower()
    fee = field(fields, "fee").lower()
    login = field(fields, "login").lower()
    notes = []
    if issue_number:
        notes.append(f"issue #{issue_number}")
    evidence = field(fields, "evidence")
    if evidence:
        notes.append(f"evidence: {evidence}")

    row.update({
        "host": norm_host(fields.get("host", "")),
        "source": "issue",
        "added_date": (today or datetime.date.today()).isoformat(),
        "status": "pending",
        "suggested_category": category if category in CATEGORIES else "",
        "suggested_submit_url": field(fields, "submit_url"),
        "suggested_fee": fee if fee in FEES else "",
        "suggested_login": login if login in LOGINS else "",
        "notes": "; ".join(notes),
    })
    return row


def build_measured_row(fields: dict, issue_number: int) -> dict:
    row = {column: "" for column in BL_COLUMNS}
    notes = [f"issue #{issue_number}"]
    if field(fields, "notes"):
        notes.append(field(fields, "notes"))
    row.update({
        "host": norm_host(fields["host"]),
        "target_site": field(fields, "target_site"),
        "category": field(fields, "category").lower(),
        "fee": field(fields, "fee").lower(),
        "login": field(fields, "login").lower(),
        "status": field(fields, "status").lower(),
        "rel": "" if field(fields, "rel").lower() == "not_measured" else field(fields, "rel").lower(),
        "submit_url": field(fields, "submit_url"),
        "verified_date": field(fields, "verified_date"),
        "evidence_url": field(fields, "evidence_url"),
        "ai_related": field(fields, "ai_related").lower(),
        "notes": "; ".join(notes),
    })
    row["score"] = str(score_row(row))
    return row


def transform_rows(
    kind: str,
    fields: dict,
    issue_number: int,
    created_at: str,
    backlink_rows: list[dict],
    candidate_rows: list[dict],
) -> dict:
    """Return a complete in-memory transformation or a non-publishable outcome."""
    errors = validate_candidate(fields) if kind == "candidate" else validate_measured(fields)
    host = norm_host(fields.get("host", ""))
    if errors:
        return {"outcome": "invalid", "errors": errors, "host": host if valid_host(host) else ""}

    if kind == "candidate":
        if host_key(host) in {host_key(row.get("host")) for row in backlink_rows + candidate_rows}:
            return {"outcome": "duplicate", "errors": [], "host": host, "score": None}
        created = datetime.datetime.fromisoformat(created_at.replace("Z", "+00:00")).date()
        row = build_candidate_row(fields, issue_number=issue_number, today=created)
        return {
            "outcome": "valid",
            "errors": [],
            "host": host,
            "score": None,
            "backlinks": backlink_rows,
            "candidates": candidate_rows + [row],
        }

    row = build_measured_row(fields, issue_number)
    updated_backlinks = list(backlink_rows)
    matching = [index for index, existing in enumerate(backlink_rows) if host_key(existing.get("host")) == host_key(host)]
    if matching:
        index = matching[0]
        old_target = url_hostname(backlink_rows[index].get("target_site"))
        new_target = url_hostname(row["target_site"])
        if not old_target or not new_target or old_target != new_target:
            return {
                "outcome": "invalid",
                "errors": [_error("target_site", "target_conflict", "This host already has a measured row for another target / 该域名已有其他目标的实测记录")],
                "host": host,
            }
        updated_backlinks[index] = row
    else:
        updated_backlinks.append(row)
    updated_candidates = [existing for existing in candidate_rows if host_key(existing.get("host")) != host_key(host)]
    if updated_backlinks == backlink_rows and updated_candidates == candidate_rows:
        return {"outcome": "duplicate", "errors": [], "host": host, "score": score_row(row)}
    return {
        "outcome": "valid",
        "errors": [],
        "host": host,
        "score": score_row(row),
        "backlinks": updated_backlinks,
        "candidates": updated_candidates,
    }


def _load_transformation(root: Path, kind: str, fields: dict, issue: int, created_at: str) -> dict:
    backlinks = _read_rows(root / "data" / "backlinks.csv", BL_COLUMNS)
    candidates = _read_rows(root / "data" / "candidates.csv", CAND_COLUMNS)
    return transform_rows(kind, fields, issue, created_at, backlinks, candidates)


def _result(kind: str, issue: int, transformation: dict) -> dict:
    result = {
        "schema_version": 1,
        "kind": kind,
        "issue": issue,
        "outcome": transformation["outcome"],
        "host": transformation.get("host", ""),
        "score": transformation.get("score"),
        "errors": transformation.get("errors", []),
        "files": [],
    }
    return result


def _comment(result: dict) -> str:
    outcome = result["outcome"]
    lines = [COMMENT_MARKER, "## Backlink Radar intake / 收录校验", ""]
    if outcome == "valid":
        lines.append("✅ Validation passed. A maintainer must review the evidence and apply `ready-to-intake`; only then can automation prepare a PR.")
        lines.append("✅ 校验通过。维护者仍需人工审核证据并添加 `ready-to-intake`，之后才会生成 PR。")
    elif outcome == "duplicate":
        lines.append("ℹ️ This host and report are already represented, so no PR is needed / 该记录已存在，无需创建 PR。")
    else:
        lines.append("❌ Please correct these fields, then wait for a fresh maintainer review / 请修正以下字段，之后需要重新人工审核：")
        lines.append("")
        lines.extend(f"- `{error['field']}`: {error['message']}" for error in result["errors"])
    lines.extend(["", "Automation only validates data and prepares PRs; it never submits to external sites / 自动化只校验数据并生成 PR，不会执行真实外链提交。", ""])
    return "\n".join(lines)


def _write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _check_body_digest(body: bytes, expected: str) -> None:
    if not re.fullmatch(r"[0-9a-f]{64}", expected or ""):
        raise ValueError("invalid body digest")
    if hashlib.sha256(body).hexdigest() != expected:
        raise ValueError("issue body changed before preparation")


def _prepare_payload(root: Path, output: Path, kind: str, issue: int, transformation: dict) -> list[str]:
    """Build and validate an isolated payload; never modify the source checkout."""
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise ValueError("output directory already exists")
    stage = Path(tempfile.mkdtemp(prefix=".intake-stage-", dir=output.parent))
    try:
        workspace = stage / "workspace"
        staged_backlinks = workspace / "data" / "backlinks.csv"
        staged_candidates = workspace / "data" / "candidates.csv"
        _write_rows(staged_backlinks, BL_COLUMNS, transformation["backlinks"])
        _write_rows(staged_candidates, CAND_COLUMNS, transformation["candidates"])

        errors = validate_files(staged_backlinks, staged_candidates)
        errors += validate_submit_flows(root / "data" / "submit-flows")
        errors += audit_scores(transformation["backlinks"])
        if errors:
            raise ValueError("transformed data failed validation")

        documents = {}
        for name, language in render.README_LANGUAGES.items():
            documents[name] = render.render_document(
                (root / name).read_text(encoding="utf-8"),
                backlinks_path=staged_backlinks,
                candidates_path=staged_candidates,
                language=language,
                document_name=name,
            )
        snapshot = exporter.build_snapshot(staged_backlinks, staged_candidates, root / "data" / "submit-flows")
        generated = {
            path.relative_to(exporter.ROOT).as_posix(): content
            for path, content in exporter.build_assets(
                snapshot,
                skill_path=root / "skills" / "backlink-radar" / "SKILL.md",
                protocol_path=root / "docs" / "AGENT-PROTOCOL.md",
                flows_dir=root / "data" / "submit-flows",
            ).items()
        }
        generated.update(documents)

        bundle = stage / "bundle"
        payload = bundle / "payload"
        source_contents = {}
        for relative, columns, rows, staged in (
            ("data/backlinks.csv", BL_COLUMNS, transformation["backlinks"], staged_backlinks),
            ("data/candidates.csv", CAND_COLUMNS, transformation["candidates"], staged_candidates),
        ):
            source = root / relative
            data_rows = [{column: row.get(column, "") for column in columns} for row in rows]
            unchanged = _read_rows(source, columns) == data_rows
            source_contents[relative] = source.read_bytes() if unchanged else staged.read_bytes()
        for relative, content in generated.items():
            if relative.startswith("site/public/flows/"):
                continue
            source_contents[relative] = content.encode("utf-8")

        files = []
        for relative, content in sorted(source_contents.items()):
            current = root / relative
            if current.exists() and current.read_bytes() == content:
                continue
            if relative not in ALLOWED_PAYLOAD_PATHS[kind]:
                raise ValueError("generated payload path is not allowed")
            destination = payload / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(content)
            files.append(relative)
        if kind == "candidate" and "data/candidates.csv" not in files:
            raise ValueError("candidate source did not change")
        if kind == "measured" and "data/backlinks.csv" not in files:
            raise ValueError("measured source did not change")

        manifest = {
            "schema_version": 1,
            "outcome": "valid",
            "kind": kind,
            "issue": issue,
            "host": transformation["host"],
            "score": transformation.get("score"),
            "files": [
                {"path": relative, "sha256": _sha256(payload / relative)}
                for relative in files
            ],
        }
        _write_json(bundle / "manifest.json", manifest)
        os.replace(bundle, output)
        return files
    finally:
        shutil.rmtree(stage, ignore_errors=True)


def _safe_relative_path(value: str, allowed: set[str]) -> str:
    if not value or "\\" in value or value.startswith("/"):
        raise ValueError("unsafe payload path")
    parts = value.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        raise ValueError("unsafe payload path")
    normalized = PurePosixPath(value).as_posix()
    if normalized != value or value not in allowed:
        raise ValueError("payload path is not allowed")
    return value


def verify_payload(
    payload: Path,
    manifest_path: Path,
    root: Path,
    expected_kind: str,
    expected_issue: int,
    apply: bool = False,
) -> list[str]:
    """Verify manifest paths and hashes, then optionally apply regular files."""
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("schema_version") != 1 or manifest.get("outcome") != "valid":
        raise ValueError("invalid payload manifest")
    if manifest.get("kind") != expected_kind or manifest.get("issue") != expected_issue:
        raise ValueError("payload identity mismatch")
    if not valid_host(manifest.get("host", "")):
        raise ValueError("invalid payload host")
    entries = manifest.get("files")
    if not isinstance(entries, list) or not entries:
        raise ValueError("payload has no files")

    allowed = ALLOWED_PAYLOAD_PATHS[expected_kind]
    paths = []
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {"path", "sha256"}:
            raise ValueError("invalid payload entry")
        relative = _safe_relative_path(entry["path"], allowed)
        if relative in paths or not re.fullmatch(r"[0-9a-f]{64}", entry["sha256"]):
            raise ValueError("invalid or duplicate payload entry")
        source = payload / relative
        mode = source.lstat().st_mode
        if not stat.S_ISREG(mode) or stat.S_ISLNK(mode) or _sha256(source) != entry["sha256"]:
            raise ValueError("payload file verification failed")
        paths.append(relative)
    if expected_kind == "candidate" and "data/candidates.csv" not in paths:
        raise ValueError("candidate source missing")
    if expected_kind == "measured" and "data/backlinks.csv" not in paths:
        raise ValueError("measured source missing")

    discovered = []
    for directory, dirnames, filenames in os.walk(payload):
        base = Path(directory)
        for name in dirnames:
            if (base / name).is_symlink():
                raise ValueError("payload symlink directory rejected")
        for name in filenames:
            source = base / name
            if source.is_symlink() or not stat.S_ISREG(source.lstat().st_mode):
                raise ValueError("payload non-regular file rejected")
            discovered.append(source.relative_to(payload).as_posix())
    if sorted(discovered) != sorted(paths):
        raise ValueError("unmanifested payload file")

    root = root.resolve()
    destinations = {}
    for relative in paths:
        unresolved = root / relative
        if unresolved.is_symlink():
            raise ValueError("payload destination symlink rejected")
        destination = unresolved.resolve()
        if root not in destination.parents:
            raise ValueError("payload destination escapes checkout")
        if destination.exists() and not destination.is_file():
            raise ValueError("unsafe payload destination")
        destinations[relative] = destination

    if apply:
        for relative in paths:
            destination = destinations[relative]
            destination.parent.mkdir(parents=True, exist_ok=True)
            temporary = destination.parent / ("." + destination.name + ".intake-tmp")
            try:
                shutil.copyfile(payload / relative, temporary)
                os.replace(temporary, destination)
            finally:
                if temporary.exists():
                    temporary.unlink()
    return paths


def _new_parser(subparsers, name: str):
    parser = subparsers.add_parser(name)
    parser.add_argument("--kind", choices=("candidate", "measured"), required=True)
    parser.add_argument("--body", required=True)
    parser.add_argument("--issue", type=int, required=True)
    parser.add_argument("--created-at", required=True)
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--result", required=True)
    parser.add_argument("--comment")
    return parser


def _run_automation(args) -> int:
    if args.issue <= 0:
        raise ValueError("invalid issue number")
    body_bytes = Path(args.body).read_bytes()
    body = body_bytes.decode("utf-8")
    fields, parse_errors = parse_issue_form(body, args.kind)
    transformation = _load_transformation(Path(args.root), args.kind, fields, args.issue, args.created_at)
    if parse_errors:
        transformation = {
            "outcome": "invalid",
            "errors": parse_errors + transformation.get("errors", []),
            "host": transformation.get("host", ""),
        }
    result = _result(args.kind, args.issue, transformation)
    if args.command == "prepare" and result["outcome"] == "valid":
        _check_body_digest(body_bytes, args.expected_body_sha256)
        result["files"] = _prepare_payload(Path(args.root), Path(args.output_dir), args.kind, args.issue, transformation)
    _write_json(Path(args.result), result)
    if args.comment:
        Path(args.comment).write_text(_comment(result), encoding="utf-8")
    print(f"outcome={result['outcome']} kind={args.kind} issue={args.issue} host={result['host'] or 'unknown'}")
    return 0


def _legacy_main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Append a candidate from an issue form")
    parser.add_argument("body", nargs="?", default="-")
    parser.add_argument("--issue", type=int, default=0)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    body = sys.stdin.read() if args.body == "-" else Path(args.body).read_text(encoding="utf-8")
    fields, parse_errors = parse_issue_form(body, "candidate")
    errors = parse_errors + validate_candidate(fields)
    if errors:
        for error in errors:
            print(f"ERROR: {error['message']}")
        return 1
    host = norm_host(fields["host"])
    if host in known_hosts():
        print(f"SKIP: {host} already present in candidates/backlinks data")
        return 0
    if args.dry_run:
        print("dry run — nothing written")
        return 0
    row = build_candidate_row(fields, issue_number=args.issue)
    write_header = not CANDIDATES.exists() or CANDIDATES.stat().st_size == 0
    if not write_header:
        _read_rows(CANDIDATES, CAND_COLUMNS)
    with CANDIDATES.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CAND_COLUMNS)
        if write_header:
            writer.writeheader()
        writer.writerow(row)
    print(f"appended candidate {host}")
    return 0


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] not in {"validate", "prepare", "verify-payload"}:
        return _legacy_main(argv)
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    _new_parser(subparsers, "validate")
    prepare = _new_parser(subparsers, "prepare")
    prepare.add_argument("--expected-body-sha256", required=True)
    prepare.add_argument("--output-dir", required=True)
    verify = subparsers.add_parser("verify-payload")
    verify.add_argument("--payload", required=True)
    verify.add_argument("--manifest", required=True)
    verify.add_argument("--root", required=True)
    verify.add_argument("--kind", choices=("candidate", "measured"), required=True)
    verify.add_argument("--issue", type=int, required=True)
    verify.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command == "verify-payload":
            paths = verify_payload(Path(args.payload), Path(args.manifest), Path(args.root), args.kind, args.issue, args.apply)
            print(f"OK: verified {len(paths)} payload files")
            return 0
        return _run_automation(args)
    except (OSError, ValueError, csv.Error, json.JSONDecodeError):
        print("ERROR: intake failed without changing source data")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
