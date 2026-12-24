#!/usr/bin/env python3
"""backlink-radar scoring script.

Reads data/backlinks.csv, scores each row per the published formula,
and prints a ranked list. The `score` column in the CSV is treated as
a claim; this script recomputes it from the raw fields so the data
file and README table can be audited independently.

Formula (see README.md for the rationale):

    category : launch=30  directory=20  profile=10  comment=2
    status   : live=25    (submitted/dead=0)
    rel      : dofollow=20  nofollow=5  (unverified=0)
    submit   : has a public submit URL = 10
    login    : no registration=8  email verification only=4
    topic    : AI-tool related site=12
    fee      : free=5  free_upsell=3  paid=0

Usage:
    python3 scripts/score.py            # print ranked table
    python3 scripts/score.py --check    # exit 1 if stored score mismatches
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

from radar_utils import field

ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = ROOT / "data" / "backlinks.csv"

CATEGORY_POINTS = {"launch": 30, "directory": 20, "profile": 10, "comment": 2}
STATUS_POINTS = {"live": 25, "submitted": 0, "dead": 0}
REL_POINTS = {"dofollow": 20, "nofollow": 5}
LOGIN_POINTS = {"none": 8, "email": 4, "account": 0}
FEE_POINTS = {"free": 5, "free_upsell": 3, "paid": 0}
SUBMIT_POINTS = 10
AI_POINTS = 12
MAX_SCORE = 110
TIER_THRESHOLD = 60


def score_row(row: dict) -> int:
    score = CATEGORY_POINTS.get(field(row, "category").lower(), 0)
    score += STATUS_POINTS.get(field(row, "status").lower(), 0)
    rel = field(row, "rel").lower()
    score += REL_POINTS.get(rel, 0) if rel else 0
    if field(row, "submit_url"):
        score += SUBMIT_POINTS
    score += LOGIN_POINTS.get(field(row, "login").lower(), 0)
    if field(row, "ai_related").lower() in ("yes", "true", "1"):
        score += AI_POINTS
    score += FEE_POINTS.get(field(row, "fee").lower(), 0)
    return score


def audit_scores(rows: list[dict]) -> list[str]:
    """Return readable stored-score errors while always recomputing each row."""
    errors = []
    for row in rows:
        host = field(row, "host") or "<unknown>"
        computed = score_row(row)
        row["_computed"] = computed
        stored = field(row, "score")
        if not stored:
            errors.append(f"MISSING {host}: stored score is empty (computed={computed})")
            continue
        try:
            stored_score = int(stored)
        except (TypeError, ValueError):
            errors.append(f"INVALID {host}: stored score {stored!r} is not an integer (computed={computed})")
            continue
        if stored_score != computed:
            errors.append(f"MISMATCH {host}: stored={stored} computed={computed}")
    return errors


def load_rows() -> list[dict]:
    with CSV_PATH.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main() -> int:
    check_only = "--check" in sys.argv
    rows = load_rows()
    if not rows:
        print("data/backlinks.csv is empty")
        return 0

    errors = audit_scores(rows)
    if check_only:
        if errors:
            for error in errors:
                print(error)
            return 1
        print(f"OK: all {len(rows)} stored scores match the formula")
        return 0

    rows.sort(key=lambda r: (-r["_computed"], field(r, "host")))
    width = max(len(field(r, "host")) for r in rows)
    print(f"{'score':>5}  {'host':<{width}}  {'category':<10} {'status':<10} {'rel':<10} fee")
    print("-" * (width + 46))
    for r in rows:
        print(
            f"{r['_computed']:>5}  {field(r, 'host'):<{width}}  {field(r, 'category'):<10} "
            f"{field(r, 'status'):<10} {field(r, 'rel') or '-':<10} {field(r, 'fee')}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
