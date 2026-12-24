#!/usr/bin/env python3
"""Export the public, deterministic data snapshot used by presentation sites.

Only measured backlink rows and aggregate candidate statistics cross this
boundary. Candidate hosts and other row-level candidate fields never appear in
the generated JSON or llms.txt.

    python3 scripts/export_site_data.py
    python3 scripts/export_site_data.py --check
"""

from __future__ import annotations

import csv
import datetime
import json
import sys
from pathlib import Path
from typing import Optional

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
DATA_JSON = ROOT / "site" / "data" / "radar.json"
LLMS_TXT = ROOT / "site" / "public" / "llms.txt"

PUBLIC_ROW_FIELDS = (
    "host",
    "target_site",
    "category",
    "fee",
    "login",
    "status",
    "rel",
    "submit_url",
    "verified_date",
    "evidence_url",
    "ai_related",
    "notes",
)


def _read_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _latest_date(rows: list[dict], field: str) -> Optional[str]:
    dates = [row[field] for row in rows if row.get(field)]
    return max(datetime.date.fromisoformat(value) for value in dates).isoformat() if dates else None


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
        {
            "dimension": dimension,
            "values": [{"value": value, "points": points} for value, points in values.items()],
        }
        for dimension, values in dimensions
    ]


def build_snapshot(backlinks_path: Optional[Path] = None, candidates_path: Optional[Path] = None) -> dict:
    source_rows = _read_csv(backlinks_path or BACKLINKS)
    records = []
    for source in source_rows:
        record = {field: source.get(field) or "" for field in PUBLIC_ROW_FIELDS}
        record["score"] = score_row(source)
        records.append(record)
    records.sort(key=lambda row: (-row["score"], row["host"]))

    candidates = _read_csv(candidates_path or CANDIDATES)
    total = len(candidates)
    submit_entry = sum(1 for row in candidates if row.get("submit_probe"))
    snapshot = {
        "schema_version": 1,
        "records": records,
        "summary": {
            "total": len(records),
            "live": sum(1 for row in records if row["status"] == "live"),
            "submitted": sum(1 for row in records if row["status"] == "submitted"),
            "dead": sum(1 for row in records if row["status"] == "dead"),
            "categories": sorted({row["category"] for row in records if row["category"]}),
        },
        "candidates": {
            "total": total,
            "reachable": sum(1 for row in candidates if row.get("probe_status") == "ok"),
            "submit_entry": submit_entry,
            "ai_submit": sum(1 for row in candidates if row.get("submit_probe") and row.get("ai_signal") == "yes"),
            "pending": sum(1 for row in candidates if row.get("status") == "pending"),
        },
        "snapshots": {
            "measured": _latest_date(source_rows, "verified_date"),
            "candidates": _latest_date(candidates, "probed_date"),
        },
        "formula": _formula(),
        "max_score": MAX_SCORE,
        "tier_threshold": TIER_THRESHOLD,
    }
    return snapshot


def build_llms(snapshot: dict) -> str:
    summary = snapshot["summary"]
    return (
        "# backlink-radar\n\n"
        "A living, measured database of backlink sites. Every published row comes from a real "
        "submission: measured fee/login/rel, reproducible scores, weekly drift checks. The "
        "presentation is a static snapshot; candidate rows remain private and only aggregate "
        "queue statistics are exported.\n\n"
        "- Home: https://backlink.wencai.app\n"
        f"- Measured rows: {summary['total']} (live: {summary['live']})\n"
        f"- Candidate queue: {snapshot['candidates']['total']} aggregate-only rows\n"
        "- Scoring formula: https://backlink.wencai.app/#scoring\n"
    )


def build_assets(snapshot: dict) -> dict[Path, str]:
    return {
        DATA_JSON: json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n",
        LLMS_TXT: build_llms(snapshot),
    }


def main() -> int:
    check_only = "--check" in sys.argv
    assets = build_assets(build_snapshot())

    if check_only:
        stale = []
        for path, expected in assets.items():
            current = path.read_text(encoding="utf-8") if path.exists() else None
            if current != expected:
                stale.append(path.relative_to(ROOT))
        if stale:
            for path in stale:
                print(f"stale or missing: {path}")
            return 1
        print("OK: public site data matches the CSV files")
        return 0

    for path, content in assets.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        print(f"generated: {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
