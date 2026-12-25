#!/usr/bin/env python3
"""Export deterministic public assets for the static backlink-radar site.

Measured rows and eligible, still-pending candidates are public. Every other
candidate remains represented only by aggregate counts.

    python3 scripts/export_site_data.py
    python3 scripts/export_site_data.py --check
"""

from __future__ import annotations

import csv
import datetime
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Optional

from candidate_score import (
    CANDIDATE_MAX_SCORE,
    CANDIDATE_SCORE_VERSION,
    assess_candidate,
)
from score import (
    AI_POINTS,
    CATEGORY_POINTS,
    FEE_POINTS,
    LOGIN_POINTS,
    MAX_SCORE,
    REL_POINTS,
    STATUS_POINTS,
    SUBMIT_POINTS,
    TIER_THRESHOLD,
    score_row,
)

ROOT = Path(__file__).resolve().parent.parent
BACKLINKS = ROOT / "data" / "backlinks.csv"
CANDIDATES = ROOT / "data" / "candidates.csv"
FLOWS = ROOT / "data" / "submit-flows"
SKILL = ROOT / "skills" / "backlink-radar" / "SKILL.md"
PROTOCOL = ROOT / "docs" / "AGENT-PROTOCOL.md"
DATA_JSON = ROOT / "site" / "data" / "radar.json"
PUBLIC_JSON = ROOT / "site" / "public" / "backlinks.json"
LLMS_TXT = ROOT / "site" / "public" / "llms.txt"
PUBLIC_SKILL = ROOT / "site" / "public" / "skill" / "SKILL.md"
PUBLIC_PROTOCOL = ROOT / "site" / "public" / "agent-protocol.md"
PUBLIC_FLOWS = ROOT / "site" / "public" / "flows"
HOME = "https://backlink.wencai.app"

PUBLIC_ROW_FIELDS = (
    "host", "target_site", "category", "fee", "login", "status", "rel",
    "submit_url", "verified_date", "evidence_url", "ai_related", "notes",
)
PUBLIC_CANDIDATE_FIELDS = (
    "host", "added_date", "suggested_category", "suggested_fee",
    "suggested_login", "probe_status", "probe_http", "probe_title",
    "ai_signal", "submit_probe", "probed_date", "submit_http",
    "submit_title", "submit_lang", "submit_form", "probe_category",
    "probe_fee", "probe_login",
)


def _read_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _dates(rows: list[dict], column: str) -> list[str]:
    return [row[column] for row in rows if row.get(column)]


def _latest_date(rows: list[dict], column: str) -> Optional[str]:
    values = _dates(rows, column)
    return max(datetime.date.fromisoformat(value) for value in values).isoformat() if values else None


def _oldest_date(rows: list[dict], column: str) -> Optional[str]:
    values = _dates(rows, column)
    return min(datetime.date.fromisoformat(value) for value in values).isoformat() if values else None


def eligible_candidate(row: dict) -> bool:
    return (
        row.get("status") == "pending"
        and row.get("probe_status") == "ok"
        and bool((row.get("submit_probe") or "").strip())
    )


def _flow_hosts(flows_dir: Path) -> set[str]:
    hosts = set()
    if not flows_dir.exists():
        return hosts
    for path in flows_dir.glob("*.json"):
        flow = json.loads(path.read_text(encoding="utf-8"))
        if flow.get("host") != path.stem:
            raise ValueError(f"submit flow host does not match filename: {path}")
        hosts.add(path.stem)
    return hosts


def _formula() -> list[dict]:
    dimensions = (
        ("category", CATEGORY_POINTS),
        ("status", STATUS_POINTS),
        ("rel", REL_POINTS),
        ("submit_entry", {"public": SUBMIT_POINTS}),
        ("login", LOGIN_POINTS),
        ("ai_related", {"yes": AI_POINTS}),
        ("fee", FEE_POINTS),
    )
    return [
        {"dimension": dimension, "values": [{"value": value, "points": points} for value, points in values.items()]}
        for dimension, values in dimensions
    ]


def build_snapshot(
    backlinks_path: Optional[Path] = None,
    candidates_path: Optional[Path] = None,
    flows_dir: Optional[Path] = None,
) -> dict:
    source_rows = _read_csv(backlinks_path or BACKLINKS)
    candidates = _read_csv(candidates_path or CANDIDATES)
    flow_hosts = _flow_hosts(flows_dir or FLOWS)

    records = []
    for source in source_rows:
        record = {column: source.get(column) or "" for column in PUBLIC_ROW_FIELDS}
        record["score"] = score_row(source)
        record["flow_url"] = f"/flows/{record['host']}.json" if record["host"] in flow_hosts else ""
        records.append(record)
    records.sort(key=lambda row: (-row["score"], row["host"]))

    candidate_records = []
    for source in candidates:
        if not eligible_candidate(source):
            continue
        record = {column: source.get(column) or "" for column in PUBLIC_CANDIDATE_FIELDS}
        record.update(assess_candidate(source))
        record["flow_url"] = f"/flows/{record['host']}.json" if record["host"] in flow_hosts else ""
        candidate_records.append(record)
    candidate_records.sort(key=lambda row: row["host"])

    status_counts = {status: sum(1 for row in candidates if row.get("probe_status") == status)
                     for status in ("ok", "blocked", "dead", "error")}
    status_counts["unprobed"] = sum(1 for row in candidates if not row.get("probe_status"))
    total = len(candidates)
    snapshot = {
        "schema_version": 3,
        "records": records,
        "candidate_records": candidate_records,
        "summary": {
            "total": len(records),
            "live": sum(1 for row in records if row["status"] == "live"),
            "submitted": sum(1 for row in records if row["status"] == "submitted"),
            "dead": sum(1 for row in records if row["status"] == "dead"),
            "categories": sorted({row["category"] for row in records if row["category"]}),
        },
        "candidates": {
            "total": total,
            "probed": sum(1 for row in candidates if row.get("probe_status")),
            "reachable": status_counts["ok"],
            "submit_entry": sum(1 for row in candidates if row.get("submit_probe")),
            "eligible": len(candidate_records),
            "withheld": total - len(candidate_records),
            "ai_submit": sum(1 for row in candidate_records if row["ai_signal"] == "yes"),
            "pending": sum(1 for row in candidates if row.get("status") == "pending"),
            "status_counts": status_counts,
        },
        "snapshots": {
            "measured": _latest_date(source_rows, "verified_date"),
            "candidates": _latest_date(candidates, "probed_date"),
            "candidates_oldest": _oldest_date(candidates, "probed_date"),
        },
        "formula": _formula(),
        "max_score": MAX_SCORE,
        "tier_threshold": TIER_THRESHOLD,
        "candidate_formula": [
            dimension for dimension in _formula()
            if dimension["dimension"] not in ("status", "rel")
        ],
        "candidate_max_score": CANDIDATE_MAX_SCORE,
        "candidate_score_version": CANDIDATE_SCORE_VERSION,
    }
    return snapshot


def build_llms(snapshot: dict) -> str:
    summary = snapshot["summary"]
    candidates = snapshot["candidates"]
    return (
        "# backlink-radar\n\n"
        "Measured backlink observations and eligible submission candidates. Candidate publication "
        "requires status=pending, probe_status=ok, and a non-empty submit_probe. Eligible candidates "
        "are unmeasured; their submission_priority is a probe-based estimate on a separate 65-point scale, "
        "not evidence of a live backlink. Probing is not submission. All other candidates remain aggregate-only.\n\n"
        f"- Home: {HOME}\n"
        f"- JSON: {HOME}/backlinks.json\n"
        f"- Agent protocol: {HOME}/agent-protocol.md\n"
        f"- Agent Skill: {HOME}/skill/SKILL.md\n"
        f"- Measured rows: {summary['total']} (live: {summary['live']})\n"
        f"- Eligible candidates: {candidates['eligible']} of {candidates['total']} queue rows\n"
        f"- Scoring formula: {HOME}/#scoring\n"
    )


def build_assets(
    snapshot: dict,
    skill_path: Optional[Path] = None,
    protocol_path: Optional[Path] = None,
    flows_dir: Optional[Path] = None,
) -> dict[Path, str]:
    serialized = json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n"
    assets = {
        DATA_JSON: serialized,
        PUBLIC_JSON: serialized,
        LLMS_TXT: build_llms(snapshot),
        PUBLIC_SKILL: (skill_path or SKILL).read_text(encoding="utf-8"),
        PUBLIC_PROTOCOL: (protocol_path or PROTOCOL).read_text(encoding="utf-8"),
    }
    source_flows = flows_dir or FLOWS
    if source_flows.exists():
        for path in sorted(source_flows.glob("*.json")):
            assets[PUBLIC_FLOWS / path.name] = path.read_text(encoding="utf-8")
    return assets


def _write_atomic(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, prefix=path.name + ".", delete=False) as handle:
            temporary = handle.name
            handle.write(content)
        os.replace(temporary, path)
        temporary = None
    finally:
        if temporary:
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass


def main() -> int:
    check_only = "--check" in sys.argv
    snapshot = build_snapshot()
    assets = build_assets(snapshot)

    if check_only:
        stale = []
        for path, expected in assets.items():
            current = path.read_text(encoding="utf-8") if path.exists() else None
            if current != expected:
                stale.append(path.relative_to(ROOT))
        for path in sorted(PUBLIC_FLOWS.glob("*.json")):
            if path not in assets:
                stale.append(path.relative_to(ROOT))
        if stale:
            for path in stale:
                print(f"stale or missing: {path}")
            return 1
        print("OK: public site data matches the source files")
        return 0

    for path, content in assets.items():
        _write_atomic(path, content)
        print(f"generated: {path.relative_to(ROOT)}")
    for path in sorted(PUBLIC_FLOWS.glob("*.json")):
        if path not in assets:
            path.unlink()
            print(f"removed stale: {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
