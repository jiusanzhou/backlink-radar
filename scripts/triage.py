#!/usr/bin/env python3
"""backlink-radar candidate triage.

Polite batch probe of data/candidates.csv: for each pending host,
(1) fetch the homepage, (2) record title + a candidate submission
link found on the page, (3) optionally verify that link is live.
This is reconnaissance only — it never submits anything.

Politeness rules:
- serial requests, ~0.8s + jitter between requests
- honours robots.txt Disallow: / (skips site, marks blocked)
- identifies itself via a custom User-Agent with the repo URL
- max 2 requests per host (homepage + one submit-link check)

Results are written back into data/candidates.csv columns:
    probe_status   ok | blocked | dead | error
    probe_http     last meaningful HTTP status
    probe_title    <title> text, trimmed to 120 chars
    ai_signal      yes/no/"" (title/meta keywords heuristic)
    submit_probe   absolute URL of a likely submission entry
    probed_date    date of the probe

Resumable: rows with a non-empty probed_date are skipped.
Usage:
    python3 scripts/triage.py                  # probe everything pending
    python3 scripts/triage.py --limit 50       # probe at most 50 rows
    python3 scripts/triage.py --host example.com
"""

from __future__ import annotations

import argparse
import csv
import datetime
import gzip
import io
import random
import re
import time
from pathlib import Path
from urllib import robotparser, request as urlreq

ROOT = Path(__file__).resolve().parent.parent
CANDIDATES = ROOT / "data" / "candidates.csv"

UA = "backlink-radar-probe/0.1 (+https://github.com/jiusanzhou/backlink-radar; polite recon, no submissions)"
TIMEOUT = 12
DELAY_RANGE = (0.5, 1.2)

SUBMIT_HINTS = re.compile(
    r"(submit|add[-_ ]?(url|site|link|website|tool)|list[-_ ]?your|suggest[-_ ]?(a|an)?[-_ ]?(site|link|tool)|"
    r"link[-_ ]?to[-_ ]?us|incorpora|agregar|incluir)",
    re.I,
)
AI_HINTS = re.compile(r"\b(ai|artificial intelligence|agent|agents|gpt|llm|chatbot|machine learning)\b", re.I)


def fetch(url: str) -> tuple[int, str]:
    """GET a URL, return (status, body_text). Non-2xx still returns status."""
    req = urlreq.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip", "Accept": "*/*"})
    try:
        with urlreq.urlopen(req, timeout=TIMEOUT) as resp:
            status = resp.status
            data = resp.read()
            if resp.headers.get("Content-Encoding") == "gzip":
                try:
                    data = gzip.decompress(data)
                except OSError:
                    pass
            return status, data.decode("utf-8", errors="replace")[:400_000]
    except urlreq.HTTPError as e:
        return e.code, ""
    except Exception:
        return 0, ""


def robots_allows(host: str, path: str = "/") -> bool:
    """Fetch robots.txt with a hard timeout (robotparser.read() has none)."""
    status, body = fetch(f"https://{host}/robots.txt")
    if status != 200 or not body:
        return True  # no/broken robots.txt -> default allow
    rp = robotparser.RobotFileParser()
    rp.parse(body.splitlines())
    try:
        return rp.can_fetch(UA, path)
    except Exception:
        return True


def extract_title(html: str) -> str:
    m = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
    if not m:
        return ""
    title = re.sub(r"\s+", " ", m.group(1)).strip()
    return title[:120]


def find_submit_link(html: str, base: str) -> str:
    """First internal link whose text/href smells like a submission entry."""
    seen: set[str] = set()
    for m in re.finditer(r'<a\b[^>]*href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', html, re.I | re.S):
        href, text = m.group(1).strip(), re.sub(r"<[^>]+>", " ", m.group(2))
        if href.lower().startswith(("mailto:", "javascript:", "tel:")):
            continue
        if href in seen:
            continue
        seen.add(href)
        probe_text = f"{href} {text}"
        if SUBMIT_HINTS.search(probe_text):
            if href.startswith("//"):
                href = "https:" + href
            elif href.startswith("/"):
                from urllib.parse import urljoin

                href = urljoin(base, href)
            elif not href.startswith("http"):
                continue
            # keep only same-site links
            if urlparse_hostname(href) == urlparse_hostname(base):
                return href
    return ""


def urlparse_hostname(url: str) -> str:
    from urllib.parse import urlparse

    h = (urlparse(url).hostname or "").lower()
    return h[4:] if h.startswith("www.") else h


def ai_signal(title: str, html: str) -> str:
    meta = ""
    m = re.search(r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']+)', html, re.I)
    if m:
        meta = m.group(1)
    if AI_HINTS.search(title) or AI_HINTS.search(meta[:300]):
        return "yes"
    return "no"


def probe(host: str) -> dict:
    out = {
        "probe_status": "error", "probe_http": "", "probe_title": "",
        "ai_signal": "", "submit_probe": "", "probed_date": datetime.date.today().isoformat(),
    }
    if not robots_allows(host, "/"):
        out["probe_status"] = "blocked"
        return out

    base = f"https://{host}/"
    status, html = fetch(base)
    out["probe_http"] = str(status)

    if status in (401, 403, 429) or status == 0:
        out["probe_status"] = "blocked" if status in (401, 403, 429) else "error"
        return out
    if status >= 400:
        out["probe_status"] = "dead"
        return out

    out["probe_status"] = "ok"
    out["probe_title"] = extract_title(html)
    out["ai_signal"] = ai_signal(out["probe_title"], html)

    link = find_submit_link(html, base)
    if link:
        s_status, _ = fetch(link)
        out["submit_probe"] = link if s_status and s_status < 400 else ""
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--limit", type=int, default=0, help="max rows to probe this run")
    ap.add_argument("--host", default="", help="probe a single host")
    ap.add_argument("--delay", type=float, default=0.0, help="extra fixed delay (seconds)")
    args = ap.parse_args()

    with CANDIDATES.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames or []
        rows = list(reader)

    for col in ("probe_status", "probe_http", "probe_title", "ai_signal", "submit_probe", "probed_date"):
        if col not in fieldnames:
            fieldnames.append(col)

    todo = []
    if args.host:
        h = args.host.lower().removeprefix("www.")
        todo = [r for r in rows if r["host"].lower().removeprefix("www.") == h]
    else:
        todo = [r for r in rows if (r.get("probed_date") or "").strip() == ""]
    if args.limit:
        todo = todo[: args.limit]

    print(f"{len(todo)} hosts to probe", flush=True)
    done = 0
    for i, row in enumerate(todo):
        host = row["host"].strip()
        result = probe(host)
        for k, v in result.items():
            row[k] = v
        done += 1
        print(
            f"[{i + 1}/{len(todo)}] {host:<40} {result['probe_status']:<8} "
            f"http={result['probe_http']:<4} ai={result['ai_signal']:<3} submit={result['submit_probe'] or '-'}",
            flush=True,
        )
        # incremental save every 10 rows
        if done % 10 == 0 or done == len(todo):
            with CANDIDATES.open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=fieldnames)
                w.writeheader()
                w.writerows(rows)
        time.sleep(random.uniform(*DELAY_RANGE) + args.delay)

    print(f"done: {done} probed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
