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
import random
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib import request as urlreq
from urllib.parse import urljoin, urlsplit

from radar_utils import field, url_hostname

ROOT = Path(__file__).resolve().parent.parent
BACKLINKS = ROOT / "data" / "backlinks.csv"

UA = "backlink-radar-check/0.1 (+https://github.com/jiusanzhou/backlink-radar; polite recon, no submissions)"
TIMEOUT = 12


class _AnchorParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "a":
            return
        values = {name.lower(): value or "" for name, value in attrs}
        href = values.get("href", "").strip()
        if href:
            self.links.append((href, values.get("rel", "")))


def fetch(url: str) -> tuple[int, str]:
    req = urlreq.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    try:
        with urlreq.urlopen(req, timeout=TIMEOUT) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")[:400_000]
    except urlreq.HTTPError as e:
        return e.code, ""
    except Exception:
        return 0, ""


def rel_of(html: str, target_host: str, base_url: str = "") -> str | None:
    """Return rel of the first exact-host link to target_host, or None."""
    target = url_hostname(target_host)
    if not target:
        return None
    parser = _AnchorParser()
    try:
        parser.feed(html)
        parser.close()
    except Exception:
        return None

    for href, rel in parser.links:
        try:
            absolute = urljoin(base_url, href) if base_url else href
            scheme = urlsplit(href).scheme
        except ValueError:
            continue
        # Without a base URL, a bare href is a relative path, not a host.
        if not base_url and not href.startswith("//") and not scheme:
            continue
        if url_hostname(absolute) != target:
            continue
        tokens = {token.lower() for token in rel.split()}
        return "nofollow" if "nofollow" in tokens else "dofollow"
    return None


def main() -> int:
    with BACKLINKS.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    drift: list[str] = []
    for row in rows:
        host = field(row, "host")
        status = field(row, "status").lower()
        target = field(row, "target_site")

        if status == "live":
            evidence = field(row, "evidence_url")
            if not evidence:
                drift.append(f"{host}: live row has no evidence_url")
                continue
            if not target:
                drift.append(f"{host}: live row has no target_site")
                continue
            code, html = fetch(evidence)
            if code == 0:
                drift.append(f"{host}: evidence_url is unreachable (HTTP 0; network failure is not confirmed link loss)")
                continue
            if code >= 400:
                drift.append(f"{host}: evidence_url returns HTTP {code} (was live)")
                continue
            current = rel_of(html, target, evidence)
            if current is None:
                drift.append(f"{host}: evidence page no longer links to {target} — backlink gone")
                continue
            stored = field(row, "rel")
            if stored and current != stored:
                drift.append(f"{host}: rel drift — stored={stored}, measured now={current} (update CSV)")
                continue
            print(f"OK   {host}: live, rel={current}")
        elif status == "submitted":
            submit_url = field(row, "submit_url")
            if not submit_url:
                print(f"SKIP {host}: submitted row without submit_url (nothing to re-probe)")
                continue
            code, _ = fetch(submit_url)
            if code == 0:
                drift.append(f"{host}: submit entry point is unreachable (HTTP 0; review before treating it as dead)")
                continue
            if code >= 400:
                drift.append(f"{host}: submit entry point returns HTTP {code} — review this submission")
                continue
            print(f"OK   {host}: submitted, entry point alive (HTTP {code})")
        else:
            print(f"SKIP {host}: status={status}")

        time.sleep(random.uniform(0.5, 1.0))

    if drift:
        print(f"\nDRIFT DETECTED ({len(drift)}):")
        for item in drift:
            print(f"  - {item}")
        return 1
    print("\nno drift")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
