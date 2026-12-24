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
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKLINKS = ROOT / "data" / "backlinks.csv"
CANDIDATES = ROOT / "data" / "candidates.csv"

BL_COLUMNS = ["score", "host", "target_site", "category", "fee", "login", "status", "rel",
              "submit_url", "verified_date", "evidence_url", "ai_related", "notes"]

CAND_COLUMNS = ["host", "source", "added_date", "status", "suggested_category",
                "suggested_submit_url", "suggested_fee", "suggested_login", "notes",
                "probe_status", "probe_http", "probe_title", "ai_signal",
                "submit_probe", "probed_date"]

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
}


def valid_date(s: str) -> bool:
    try:
        datetime.date.fromisoformat(s)
        return True
    except ValueError:
        return False


def valid_host(h: str) -> bool:
    import re
    return bool(re.fullmatch(r"[a-z0-9][a-z0-9.\-]*\.[a-z0-9\-]{2,}", h.strip().lower()))


def valid_url(u: str) -> bool:
    return u.startswith(("http://", "https://")) and " " not in u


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
        hosts = set()
        for i, row in enumerate(reader, start=2):
            where = f"{label} line {i}"
            host = row.get("host", "").strip().lower()
            if not valid_host(host):
                errors.append(f"{where}: invalid host {row.get('host')!r}")
            elif host in hosts:
                errors.append(f"{where}: duplicate host {host}")
            hosts.add(host)

            for col, allowed in enums.items():
                val = (row.get(col) or "").strip().lower()
                if val not in allowed:
                    errors.append(f"{where}: {col}={val!r} not in {sorted(allowed)}")

            date_col = "verified_date" if label == "backlinks" else "added_date"
            if not valid_date(row.get(date_col, "")):
                errors.append(f"{where}: {date_col}={row.get(date_col)!r} not ISO YYYY-MM-DD")
    return hosts


def main() -> int:
    errors: list[str] = []

    bl_hosts = check_rows(BACKLINKS, BL_COLUMNS, ENUMS, "backlinks", errors)
    cand_hosts = check_rows(CANDIDATES, CAND_COLUMNS, CAND_ENUMS, "candidates", errors)

    # cross-file: no host may exist in both files
    overlap = bl_hosts & cand_hosts
    for h in sorted(overlap):
        errors.append(f"cross-file: host {h} exists in both backlinks.csv and candidates.csv")

    # backlinks-specific field rules
    if BACKLINKS.exists():
        with BACKLINKS.open(newline="", encoding="utf-8") as f:
            for i, row in enumerate(csv.DictReader(f), start=2):
                where = f"backlinks line {i}"
                status = row.get("status", "").strip().lower()
                if status == "live" and not row.get("evidence_url", "").strip():
                    errors.append(f"{where}: status=live requires evidence_url")
                if row.get("submit_url", "") and not valid_url(row["submit_url"]):
                    errors.append(f"{where}: submit_url invalid")
                ev = row.get("evidence_url", "")
                if ev and not valid_url(ev):
                    errors.append(f"{where}: evidence_url invalid")

    if errors:
        print(f"FAILED: {len(errors)} problem(s)")
        for e in errors:
            print(f"  - {e}")
        return 1
    print(f"OK: backlinks.csv ({len(bl_hosts)}) + candidates.csv ({len(cand_hosts)}) valid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
