#!/usr/bin/env python3
"""backlink-radar data validation.

Schema, enum, and cross-field integrity checks for data/backlinks.csv
and data/candidates.csv. CI runs this alongside the score/render
checks; any violation fails the build.

    python3 scripts/validate.py
"""

from __future__ import annotations

import csv
import datetime
import json
import re
import sys
from pathlib import Path

from radar_utils import field, host_key, text, valid_host, valid_url

ROOT = Path(__file__).resolve().parent.parent
BACKLINKS = ROOT / "data" / "backlinks.csv"
CANDIDATES = ROOT / "data" / "candidates.csv"
SUBMIT_FLOWS = ROOT / "data" / "submit-flows"
FLOW_PLACEHOLDERS = {
    "{{target.url}}", "{{target.host}}", "{{target.name}}",
    "{{target.description}}", "{{target.email}}",
}

BL_COLUMNS = ["score", "host", "target_site", "category", "fee", "login", "status", "rel",
              "submit_url", "verified_date", "evidence_url", "ai_related", "notes"]

CAND_COLUMNS = ["host", "source", "added_date", "status", "suggested_category",
                "suggested_submit_url", "suggested_fee", "suggested_login", "notes",
                "probe_status", "probe_http", "probe_title", "ai_signal",
                "submit_probe", "probed_date", "submit_http", "submit_title",
                "submit_lang", "submit_form", "probe_category", "probe_fee", "probe_login"]

ENUMS = {
    "category": {"launch", "directory", "profile", "comment"},
    "fee": {"free", "free_upsell", "paid"},
    "login": {"none", "email", "account"},
    "status": {"live", "submitted", "dead"},
    "rel": {"dofollow", "nofollow", ""},
    "ai_related": {"yes", "no", ""},
}
CAND_ENUMS = {
    "status": {"pending", "skipped", "measured"},
    "probe_status": {"ok", "blocked", "dead", "error", ""},
    "suggested_category": ENUMS["category"] | {""},
    "suggested_fee": ENUMS["fee"] | {""},
    "suggested_login": ENUMS["login"] | {""},
    "ai_signal": {"yes", "no", ""},
    "submit_form": {"yes", "no", ""},
    "probe_category": ENUMS["category"] | {""},
    "probe_fee": ENUMS["fee"] | {""},
    "probe_login": ENUMS["login"] | {""},
}


def valid_date(value) -> bool:
    value = text(value)
    if not value:
        return False
    try:
        datetime.date.fromisoformat(value)
        return True
    except (TypeError, ValueError):
        return False


def _structural_error(row: dict, columns: list[str]) -> str:
    """Describe extra or missing CSV fields before accessing their values."""
    problems = []
    if None in row:
        problems.append("extra field(s)")
    missing = [col for col in columns if row.get(col) is None]
    if missing:
        problems.append("missing field(s): " + ", ".join(missing))
    return "; ".join(problems)


def _valid_probe_http(value: str, status: str) -> bool:
    try:
        code = int(value)
    except (TypeError, ValueError):
        return False
    if code == 0:
        return status == "error"
    return 100 <= code <= 599


def check_rows(path: Path, columns: list[str], enums: dict, label: str, errors: list[str]) -> set[str]:
    if not path.exists():
        errors.append(f"{label}: file missing")
        return set()
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != columns:
            errors.append(
                f"{label}: columns mismatch\n  expected: {columns}\n  actual:   {reader.fieldnames}"
            )
            return set()
        hosts = set()
        for i, row in enumerate(reader, start=2):
            where = f"{label} line {i}"
            structural = _structural_error(row, columns)
            if structural:
                errors.append(f"{where}: {structural}")
                continue

            raw_host = field(row, "host").lower()
            host = host_key(raw_host)
            if not valid_host(raw_host):
                errors.append(f"{where}: invalid host {row.get('host')!r}")
            elif host in hosts:
                errors.append(f"{where}: duplicate host {host}")
            else:
                hosts.add(host)

            for col, allowed in enums.items():
                val = field(row, col).lower()
                if val not in allowed:
                    errors.append(f"{where}: {col}={val!r} not in {sorted(allowed)}")

            date_col = "verified_date" if label == "backlinks" else "added_date"
            if not valid_date(row.get(date_col)):
                errors.append(f"{where}: {date_col}={row.get(date_col)!r} not ISO YYYY-MM-DD")

            if label == "backlinks":
                score = field(row, "score")
                if not score:
                    errors.append(f"{where}: score is required")
                else:
                    try:
                        int(score)
                    except (TypeError, ValueError):
                        errors.append(f"{where}: score={score!r} is not an integer")
                target = field(row, "target_site")
                if not target:
                    errors.append(f"{where}: target_site is required")
                elif not valid_host(target) and not valid_url(target):
                    errors.append(f"{where}: target_site={target!r} is not a valid host or URL")
            else:
                if not field(row, "source"):
                    errors.append(f"{where}: source is required")
                for url_col in ("suggested_submit_url", "submit_probe"):
                    url = field(row, url_col)
                    if url and not valid_url(url):
                        errors.append(f"{where}: {url_col} invalid")

                probe_status = field(row, "probe_status").lower()
                probed_date = field(row, "probed_date")
                if probed_date and not valid_date(probed_date):
                    errors.append(f"{where}: probed_date={probed_date!r} not ISO YYYY-MM-DD")
                if probe_status != "error" and probe_status and not probed_date:
                    errors.append(f"{where}: probe_status={probe_status!r} requires probed_date")
                if not probe_status and probed_date:
                    errors.append(f"{where}: probed_date requires probe_status")
                probe_http = field(row, "probe_http")
                if probe_http and not _valid_probe_http(probe_http, probe_status):
                    errors.append(f"{where}: probe_http={probe_http!r} is invalid for probe_status={probe_status!r}")
                submit_http = field(row, "submit_http")
                if submit_http and not _valid_probe_http(submit_http, probe_status):
                    errors.append(f"{where}: submit_http={submit_http!r} is invalid for probe_status={probe_status!r}")
                submit_lang = field(row, "submit_lang")
                if submit_lang and not re.fullmatch(r"[a-z0-9-]{1,35}", submit_lang):
                    errors.append(f"{where}: submit_lang={submit_lang!r} is invalid")
    return hosts


def validate_files(backlinks_path: Path = BACKLINKS, candidates_path: Path = CANDIDATES) -> list[str]:
    errors: list[str] = []
    bl_hosts = check_rows(backlinks_path, BL_COLUMNS, ENUMS, "backlinks", errors)
    cand_hosts = check_rows(candidates_path, CAND_COLUMNS, CAND_ENUMS, "candidates", errors)

    # Cross-file identity remains host-only until multi-target semantics are decided.
    for host in sorted(bl_hosts & cand_hosts):
        errors.append(f"cross-file: host {host} exists in both backlinks.csv and candidates.csv")

    if backlinks_path.exists():
        with backlinks_path.open(newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames == BL_COLUMNS:
                for i, row in enumerate(reader, start=2):
                    if _structural_error(row, BL_COLUMNS):
                        continue
                    where = f"backlinks line {i}"
                    status = field(row, "status").lower()
                    rel = field(row, "rel").lower()
                    if status == "live" and not field(row, "evidence_url"):
                        errors.append(f"{where}: status=live requires evidence_url")
                    if status == "live" and not rel:
                        errors.append(f"{where}: status=live requires measured rel")
                    if status == "dead" and not field(row, "notes"):
                        errors.append(f"{where}: status=dead requires notes explaining the outcome")
                    submit_url = field(row, "submit_url")
                    if submit_url and not valid_url(submit_url):
                        errors.append(f"{where}: submit_url invalid")
                    evidence = field(row, "evidence_url")
                    if evidence and not valid_url(evidence):
                        errors.append(f"{where}: evidence_url invalid")
    return errors


def validate_submit_flows(flows_dir: Path = SUBMIT_FLOWS) -> list[str]:
    errors: list[str] = []
    if not flows_dir.exists():
        return errors
    for path in sorted(flows_dir.glob("*.json")):
        where = f"submit-flow {path.name}"
        try:
            flow = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"{where}: invalid JSON ({exc})")
            continue
        if not isinstance(flow, dict):
            errors.append(f"{where}: root must be an object")
            continue
        host = flow.get("host")
        if not isinstance(host, str) or not valid_host(host) or host_key(host) != path.stem.lower():
            errors.append(f"{where}: host must match the filename")
        if not valid_date(flow.get("measured_on")):
            errors.append(f"{where}: measured_on must be ISO YYYY-MM-DD")
        if not valid_url(flow.get("entry")):
            errors.append(f"{where}: entry must be a valid HTTP(S) URL")
        form = flow.get("form")
        if not isinstance(form, list):
            errors.append(f"{where}: form must be an array")
            form = []
        for index, item in enumerate(form):
            prefix = f"{where} form[{index}]"
            if not isinstance(item, dict):
                errors.append(f"{prefix}: must be an object")
                continue
            if not text(item.get("field")):
                errors.append(f"{prefix}: field is required")
            if item.get("type") not in {"url", "text", "textarea", "email"}:
                errors.append(f"{prefix}: unsupported type {item.get('type')!r}")
            if not isinstance(item.get("required"), bool):
                errors.append(f"{prefix}: required must be boolean")
            if "limit_chars" in item and (not isinstance(item["limit_chars"], int) or item["limit_chars"] <= 0):
                errors.append(f"{prefix}: limit_chars must be a positive integer")
        verification = flow.get("verification")
        if not isinstance(verification, dict):
            errors.append(f"{where}: verification must be an object")
        else:
            for column in ("email_required", "account_required"):
                if not isinstance(verification.get(column), bool):
                    errors.append(f"{where}: verification.{column} must be boolean")
        if not isinstance(flow.get("captcha"), dict) or not text(flow["captcha"].get("type")):
            errors.append(f"{where}: captcha.type is required")
        if not isinstance(flow.get("success"), dict):
            errors.append(f"{where}: success must be an object")
        serialized = json.dumps(flow)
        for placeholder in re.findall(r"\{\{[^{}]+\}\}", serialized):
            if placeholder not in FLOW_PLACEHOLDERS:
                errors.append(f"{where}: unsupported placeholder {placeholder}")
    return errors


def _row_count(path: Path) -> int:
    with path.open(newline="", encoding="utf-8") as f:
        return sum(1 for _ in csv.DictReader(f))


def main() -> int:
    errors = validate_files()
    errors.extend(validate_submit_flows())
    if errors:
        print(f"FAILED: {len(errors)} problem(s)")
        for error in errors:
            print(f"  - {error}")
        return 1
    print(f"OK: backlinks.csv ({_row_count(BACKLINKS)}) + candidates.csv ({_row_count(CANDIDATES)}) valid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
