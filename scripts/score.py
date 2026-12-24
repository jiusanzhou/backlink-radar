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

ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = ROOT / "data" / "backlinks.csv"

CATEGORY_POINTS = {"launch": 30, "directory": 20, "profile": 10, "comment": 2}
STATUS_POINTS = {"live": 25, "submitted": 0, "dead": 0}
REL_POINTS = {"dofollow": 20, "nofollow": 5}
LOGIN_POINTS = {"none": 8, "email": 4, "account": 0}
FEE_POINTS = {"free": 5, "free_upsell": 3, "paid": 0}


def score_row(row: dict) -> int:
    score = CATEGORY_POINTS.get(row["category"].strip().lower(), 0)
    score += STATUS_POINTS.get(row["status"].strip().lower(), 0)
    rel = row["rel"].strip().lower()
    score += REL_POINTS.get(rel, 0) if rel else 0
    if row["submit_url"].strip():
        score += 10
    score += LOGIN_POINTS.get(row["login"].strip().lower(), 0)
    if row.get("ai_related", "yes").strip().lower() in ("yes", "true", "1"):
        score += 12
    score += FEE_POINTS.get(row["fee"].strip().lower(), 0)
    return score


def load_rows() -> list[dict]:
    with CSV_PATH.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main() -> int:
    check_only = "--check" in sys.argv
    rows = load_rows()
    if not rows:
        print("data/backlinks.csv is empty")
        return 0

    mismatches = []
    for row in rows:
        computed = score_row(row)
        stored = row.get("score", "").strip()
        if stored and int(stored) != computed:
            mismatches.append((row["host"], stored, computed))
        row["_computed"] = computed

    if check_only:
        if mismatches:
            for host, stored, computed in mismatches:
                print(f"MISMATCH {host}: stored={stored} computed={computed}")
            return 1
        print(f"OK: all {len(rows)} stored scores match the formula")
        return 0

    rows.sort(key=lambda r: r["_computed"], reverse=True)
    width = max(len(r["host"]) for r in rows)
    print(f"{'score':>5}  {'host':<{width}}  {'category':<10} {'status':<10} {'rel':<10} fee")
    print("-" * (width + 46))
    for r in rows:
        print(
            f"{r['_computed']:>5}  {r['host']:<{width}}  {r['category']:<10} "
            f"{r['status']:<10} {r['rel'] or '-':<10} {r['fee']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
