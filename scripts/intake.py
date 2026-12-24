#!/usr/bin/env python3
"""backlink-radar issue intake.

Parses a GitHub issue-form body (the format produced by the
"New site suggestion" issue template) and appends it as a pending
candidate row in data/candidates.csv.

Typical maintainer flow:

    gh issue view 42 --json body -q .body | python3 scripts/intake.py --issue 42
    cat issue-body.md | python3 scripts/intake.py --dry-run

The script never writes to data/backlinks.csv: candidates only get
promoted after someone actually measures the site (fee/login/rel/...).
"""

from __future__ import annotations

import argparse
import csv
import datetime
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CANDIDATES = ROOT / "data" / "candidates.csv"
BACKLINKS = ROOT / "data" / "backlinks.csv"

CATEGORIES = {"launch", "directory", "profile", "comment"}
FEES = {"free", "free_upsell", "paid"}
LOGINS = {"none", "email", "account"}


def parse_issue_body(body: str) -> dict:
    """Parse a GitHub issue-form body: '### Title' sections."""
    sections: dict[str, list[str]] = {}
    current: str | None = None
    for line in body.splitlines():
        stripped = line.strip()
        if stripped.startswith("### "):
            current = stripped[4:].strip()
            sections.setdefault(current, [])
        elif current is not None:
            sections[current].append(line)

    def value(*keys) -> str:
        for k in keys:
            for title, lines in sections.items():
                if k.lower() in title.lower():
                    text = "\n".join(lines).strip()
                    if text:
                        return text.splitlines()[0].strip()
        return ""

    def first_checkbox(*keys) -> bool:
        for k in keys:
            for title, lines in sections.items():
                if k.lower() in title.lower():
                    return any(re.match(r"-\s*\[[xX]\]", ln) for ln in lines)
        return False

    return {
        "host": value("Host", "域名"),
        "submit_url": value("Submit URL", "提交入口"),
        "category": value("Category", "类型"),
        "fee": value("Fee", "费用"),
        "login": value("Login", "注册门槛"),
        "evidence": value("Evidence", "证据"),
        "declared": first_checkbox("Declaration", "声明"),
    }


def norm_host(raw: str) -> str:
    h = raw.strip().lower()
    h = re.sub(r"^https?://", "", h)
    h = h.split("/")[0]
    h = h.split(":")[0]
    if h.startswith("www."):
        h = h[4:]
    return h.rstrip(".")


def valid_host(h: str) -> bool:
    return bool(re.fullmatch(r"[a-z0-9][a-z0-9.\-]*\.[a-z0-9\-]{2,}", h))


def known_hosts() -> set[str]:
    hosts = set()
    if CANDIDATES.exists():
        with CANDIDATES.open(newline="", encoding="utf-8") as f:
            hosts |= {r["host"].strip().lower() for r in csv.DictReader(f)}
    if BACKLINKS.exists():
        with BACKLINKS.open(newline="", encoding="utf-8") as f:
            hosts |= {r["host"].strip().lower() for r in csv.DictReader(f)}
    return hosts


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("body", nargs="?", default="-", help="issue body file (default: stdin)")
    ap.add_argument("--issue", type=int, default=0, help="issue number, recorded in notes")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    body = sys.stdin.read() if args.body == "-" else Path(args.body).read_text(encoding="utf-8")
    fields = parse_issue_body(body)

    host = norm_host(fields["host"] or "")
    if not host or not valid_host(host):
        print(f"ERROR: invalid or missing host: {fields['host']!r}")
        return 1

    category = fields["category"].strip().lower()
    if category not in CATEGORIES:
        category = ""
    fee = fields["fee"].strip().lower()
    if fee not in FEES:
        fee = ""
    login = fields["login"].strip().lower()
    if login not in LOGINS:
        login = ""

    notes = f"evidence: {fields['evidence']}" if fields["evidence"] else ""
    if args.issue:
        notes = (f"issue #{args.issue}; " + notes).strip("; ") if notes else f"issue #{args.issue}"
    if not fields["declared"]:
        print("WARNING: submission declaration checkbox not ticked — verify before merging")

    dupes = known_hosts()
    if host in dupes:
        print(f"SKIP: {host} already present in candidates/backlinks data")
        return 0

    row = [host, "issue", datetime.date.today().isoformat(), "pending",
           category, fields["submit_url"].strip(), fee, login, notes]
    print("candidate row:", ",".join(row))

    if args.dry_run:
        print("(dry run — nothing written)")
        return 0

    with CANDIDATES.open("a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow(row)
    print(f"appended to {CANDIDATES.relative_to(ROOT)}")
    print("next: measure the site (category/fee/login/rel/status), then move it into data/backlinks.csv")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
