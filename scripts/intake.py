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

from radar_utils import field, host_key, text, valid_host, valid_url
from validate import CAND_COLUMNS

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

    def value(*keys, multiline: bool = False) -> str:
        for key in keys:
            for title, lines in sections.items():
                if key.lower() in title.lower():
                    text = "\n".join(lines).strip()
                    if text:
                        return text if multiline else text.splitlines()[0].strip()
        return ""

    def all_checkboxes(*keys) -> bool:
        for key in keys:
            for title, lines in sections.items():
                if key.lower() in title.lower():
                    boxes = [ln for ln in lines if re.match(r"-\s*\[[ xX]\]", ln)]
                    return bool(boxes) and all(re.match(r"-\s*\[[xX]\]", ln) for ln in boxes)
        return False

    return {
        "host": value("Host", "域名"),
        "submit_url": value("Submit URL", "提交入口"),
        "category": value("Category", "类型"),
        "fee": value("Fee", "费用"),
        "login": value("Login", "注册门槛"),
        # Evidence is a textarea; later lines often contain the actual proof.
        "evidence": value("Evidence", "证据", multiline=True),
        "declared": all_checkboxes("Declaration", "声明"),
    }


def norm_host(raw: str) -> str:
    host = text(raw).lower()
    host = re.sub(r"^https?://", "", host)
    host = host.split("/")[0].split(":")[0]
    return host_key(host)


def known_hosts() -> set[str]:
    hosts = set()
    for path in (CANDIDATES, BACKLINKS):
        if path.exists():
            with path.open(newline="", encoding="utf-8") as f:
                for row in csv.DictReader(f):
                    host = host_key(row.get("host"))
                    if host:
                        hosts.add(host)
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

    submit_url = field(fields, "submit_url")
    if submit_url and not valid_url(submit_url):
        print(f"ERROR: invalid submit URL: {submit_url!r}")
        return 1

    row = build_candidate_row(fields, issue_number=args.issue)
    if not fields["declared"]:
        print("WARNING: not all submission declaration checkboxes are ticked — verify before merging")

    if host in known_hosts():
        print(f"SKIP: {host} already present in candidates/backlinks data")
        return 0

    print("candidate row:", row)
    if args.dry_run:
        print("(dry run — nothing written)")
        return 0

    write_header = not CANDIDATES.exists() or CANDIDATES.stat().st_size == 0
    if not write_header:
        with CANDIDATES.open(newline="", encoding="utf-8") as f:
            if csv.DictReader(f).fieldnames != CAND_COLUMNS:
                print(f"ERROR: {CANDIDATES} has an unexpected header; refusing to append")
                return 1
    with CANDIDATES.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CAND_COLUMNS)
        if write_header:
            writer.writeheader()
        writer.writerow(row)
    try:
        display_path = CANDIDATES.relative_to(ROOT)
    except ValueError:
        display_path = CANDIDATES
    print(f"appended to {display_path}")
    print("next: measure the site (category/fee/login/rel/status), then move it into data/backlinks.csv")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
