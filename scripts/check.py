#!/usr/bin/env python3
"""backlink-radar monitoring check.

Re-probes the measured rows in data/backlinks.csv to detect drift:

- status=live    : GET the evidence_url and verify (a) it responds,
                   (b) it still contains a link to target_site,
                   (c) the link's rel attribute still matches `rel`.
- status=submitted: GET the submit_url to confirm the entry point lives.
- status=dead    : skipped.

This is a read-only recon — it never submits anything. Exit code 1
when drift is detected, so CI can alert. State changes in the CSV are
still made by humans (or by a human-approved PR).

    python3 scripts/check.py
"""

from __future__ import annotations

import csv
import re
import sys
import time
import random
from pathlib import Path
from urllib import request as urlreq

ROOT = Path(__file__).resolve().parent.parent
BACKLINKS = ROOT / "data" / "backlinks.csv"

UA = "backlink-radar-check/0.1 (+https://github.com/jiusanzhou/backlink-radar; polite recon, no submissions)"
TIMEOUT = 12


def fetch(url: str) -> tuple[int, str]:
    req = urlreq.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    try:
        with urlreq.urlopen(req, timeout=TIMEOUT) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")[:400_000]
    except urlreq.HTTPError as e:
        return e.code, ""
    except Exception:
        return 0, ""


def rel_of(html: str, target_host: str) -> str | None:
    """rel attribute of the first link pointing at target_host, or None if gone."""
    for m in re.finditer(r"<a\b[^>]*href=[\"']([^\"']+)[\"'][^>]*>", html, re.I):
        href = m.group(1)
        if target_host.lower() in href.lower():
            tag = m.group(0)
            rel = re.search(r"rel=[\"']([^\"']*)[\"']", tag, re.I)
            rel_val = (rel.group(1).lower() if rel else "").strip()
            if "nofollow" in rel_val:
                return "nofollow"
            return "dofollow"
    return None


def main() -> int:
    with BACKLINKS.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    drift: list[str] = []
    for row in rows:
        host = row["host"].strip()
        status = row["status"].strip().lower()
        target = row.get("target_site", "").strip() or "wuma.dev"

        if status == "live":
            ev = row.get("evidence_url", "").strip()
            if not ev:
                drift.append(f"{host}: live row has no evidence_url")
                continue
            code, html = fetch(ev)
            if code == 0 or code >= 400:
                drift.append(f"{host}: evidence_url returns HTTP {code} (was live)")
                continue
            cur = rel_of(html, target)
            if cur is None:
                drift.append(f"{host}: evidence page no longer links to {target} — backlink gone")
                continue
            stored = row.get("rel", "").strip()
            if stored and cur != stored:
                drift.append(f"{host}: rel drift — stored={stored}, measured now={cur} (update CSV)")
                continue
            print(f"OK   {host}: live, rel={cur}")
        elif status == "submitted":
            su = row.get("submit_url", "").strip()
            if not su:
                print(f"SKIP {host}: submitted row without submit_url (nothing to re-probe)")
                continue
            code, _ = fetch(su)
            if code == 0 or code >= 400:
                drift.append(f"{host}: submit entry point returns HTTP {code} — review this submission")
                continue
            print(f"OK   {host}: submitted, entry point alive (HTTP {code})")
        else:
            print(f"SKIP {host}: status={status}")

        time.sleep(random.uniform(0.5, 1.0))

    if drift:
        print(f"\nDRIFT DETECTED ({len(drift)}):")
        for d in drift:
            print(f"  - {d}")
        return 1
    print("\nno drift")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
