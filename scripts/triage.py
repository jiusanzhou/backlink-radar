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
- max 3 requests per host (robots.txt + homepage + one submit-link check)

Results are written back into data/candidates.csv columns:
    probe_status   ok | blocked | dead | error
    probe_http     last meaningful HTTP status
    probe_title    <title> text, trimmed to 120 chars
    ai_signal      yes/no/"" (title/meta keywords heuristic)
    submit_probe   absolute URL of a likely submission entry
    probed_date    date of the completed attempt

Resumable: rows with a non-empty probed_date are skipped by default.
Use --retry-errors for dated failures or --refresh-all for a complete refresh.
Use --refresh-all --resume-refresh to finish today's checkpoint and retry its errors.
Usage:
    python3 scripts/triage.py                  # probe everything pending
    python3 scripts/triage.py --limit 50       # probe at most 50 rows
    python3 scripts/triage.py --retry-errors   # also retry old error rows
    python3 scripts/triage.py --refresh-all    # refresh every pending row
    python3 scripts/triage.py --refresh-all --resume-refresh
    python3 scripts/triage.py --host example.com
"""

from __future__ import annotations

import argparse
import csv
import datetime
import os
import random
import re
import stat
import tempfile
import time
from html import unescape
from pathlib import Path
from urllib import robotparser
from urllib.parse import urldefrag, urljoin, urlsplit

from radar_utils import field, host_key, url_hostname, valid_url
from safe_fetch import fetch as bounded_fetch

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
    """GET a public URL with bounded responses and validated redirects."""
    return bounded_fetch(url, UA)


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
    match = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
    if not match:
        return ""
    title = unescape(re.sub(r"\s+", " ", match.group(1)).strip())
    return title[:120]


def find_submit_link(html: str, base: str) -> str:
    """First internal link whose text/href smells like a submission entry."""
    seen: set[str] = set()
    for match in re.finditer(r'<a\b[^>]*href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', html, re.I | re.S):
        href = unescape(match.group(1).strip())
        text = unescape(re.sub(r"<[^>]+>", " ", match.group(2)))
        if href.lower().startswith(("mailto:", "javascript:", "tel:")):
            continue
        if href in seen:
            continue
        seen.add(href)
        if not SUBMIT_HINTS.search(f"{href} {text}"):
            continue
        try:
            absolute = urldefrag(urljoin(base, href))[0]
            scheme = urlsplit(absolute).scheme.lower()
        except ValueError:
            continue
        if scheme not in ("http", "https"):
            continue
        if valid_url(absolute) and url_hostname(absolute) == url_hostname(base):
            return absolute
    return ""


def urlparse_hostname(url: str) -> str:
    """Backward-compatible name for the shared hostname helper."""
    return url_hostname(url)


def ai_signal(title: str, html: str) -> str:
    meta = ""
    match = re.search(r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']+)', html, re.I)
    if match:
        meta = unescape(match.group(1))
    if AI_HINTS.search(unescape(title)) or AI_HINTS.search(meta[:300]):
        return "yes"
    return "no"


def probe(host: str) -> dict:
    out = {
        "probe_status": "error", "probe_http": "", "probe_title": "",
        "ai_signal": "", "submit_probe": "", "probed_date": "",
    }
    today = datetime.date.today().isoformat()

    def complete(status: str) -> dict:
        out["probe_status"] = status
        out["probed_date"] = today
        return out

    if not robots_allows(host, "/"):
        return complete("blocked")

    base = f"https://{host}/"
    status, html = fetch(base)
    out["probe_http"] = str(status)

    if status in (401, 403):
        return complete("blocked")
    if status in (408, 429) or status >= 500 or status == 0:
        return complete("error")
    if status >= 400:
        return complete("dead")
    # Redirects without a usable final page and empty 2xx pages are not
    # successful content probes, and should be safe to retry later.
    if not 200 <= status < 300 or not html.strip():
        return complete("error")

    out["probe_title"] = extract_title(html)
    out["ai_signal"] = ai_signal(out["probe_title"], html)

    link = find_submit_link(html, base)
    if link:
        submit_status, _ = fetch(link)
        out["submit_probe"] = link if submit_status and submit_status < 400 else ""
    return complete("ok")


def save_rows(rows: list[dict], fieldnames: list[str]) -> None:
    """Atomically save the queue so an interrupted write keeps the old CSV."""
    temporary = None
    try:
        original_mode = stat.S_IMODE(CANDIDATES.stat().st_mode)
    except FileNotFoundError:
        original_mode = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", newline="", encoding="utf-8",
            dir=str(CANDIDATES.parent), prefix=CANDIDATES.name + ".",
            suffix=".tmp", delete=False,
        ) as f:
            temporary = f.name
            writer = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        if original_mode is not None:
            os.chmod(temporary, original_mode)
        os.replace(temporary, CANDIDATES)
        temporary = None
    finally:
        if temporary:
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--limit", type=int, default=0, help="max rows to probe this run")
    ap.add_argument("--host", default="", help="probe a single host")
    ap.add_argument("--retry-errors", action="store_true", help="also retry error rows with an old probe date")
    ap.add_argument("--refresh-all", action="store_true", help="refresh every pending candidate, including dated rows")
    ap.add_argument("--resume-refresh", action="store_true", help="resume today's full refresh and retry its error rows")
    ap.add_argument("--max-seconds", type=float, default=0.0, help="stop between hosts after this time budget")
    ap.add_argument("--max-error-rate", type=float, default=0.25, help="abort a full refresh above this error fraction")
    ap.add_argument("--delay", type=float, default=0.0, help="extra fixed delay (seconds)")
    args = ap.parse_args()
    if args.resume_refresh and (not args.refresh_all or args.host):
        ap.error("--resume-refresh requires --refresh-all and cannot be combined with --host")
    today = datetime.date.today().isoformat()

    with CANDIDATES.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames or []
        rows = list(reader)

    for column in ("probe_status", "probe_http", "probe_title", "ai_signal", "submit_probe", "probed_date"):
        if column not in fieldnames:
            fieldnames.append(column)

    if args.host:
        wanted = host_key(args.host)
        todo = [row for row in rows if host_key(row.get("host")) == wanted]
    else:
        pending = [row for row in rows if field(row, "status") == "pending"]
        if args.refresh_all:
            todo = [
                row for row in pending
                if field(row, "probed_date") != today
                or field(row, "probe_status").lower() == "error"
            ] if args.resume_refresh else pending
        else:
            todo = [
                row for row in pending
                if not field(row, "probed_date")
                or (args.retry_errors and field(row, "probe_status").lower() == "error")
            ]
        todo.sort(key=lambda row: (
            bool(field(row, "probed_date")), field(row, "probed_date"), host_key(field(row, "host")),
        ))
    if args.limit:
        todo = todo[: args.limit]

    print(f"{len(todo)} hosts to probe", flush=True)
    started = time.monotonic()
    done = 0
    remaining = 0
    for i, row in enumerate(todo):
        if args.max_seconds and done and time.monotonic() - started >= args.max_seconds:
            remaining = len(todo) - done
            break
        host = field(row, "host")
        result = probe(host)
        for key, value in result.items():
            row[key] = value
        done += 1
        print(
            f"[{i + 1}/{len(todo)}] {host:<40} {result['probe_status']:<8} "
            f"http={result['probe_http']:<4} ai={result['ai_signal']:<3} submit={result['submit_probe'] or '-'}",
            flush=True,
        )
        if done % 10 == 0:
            save_rows(rows, fieldnames)
        if i + 1 < len(todo):
            time.sleep(random.uniform(*DELAY_RANGE) + args.delay)
    if done:
        save_rows(rows, fieldnames)

    full_refresh = args.refresh_all and not args.host
    if full_refresh:
        refreshed = [row for row in pending if field(row, "probed_date") == today]
        remaining = len(pending) - len(refreshed)
        errors = sum(1 for row in refreshed if field(row, "probe_status").lower() == "error")
        error_rate = errors / len(pending) if pending else 0.0
        print(f"refresh coverage: {len(refreshed)}/{len(pending)} candidates dated {today}", flush=True)
    else:
        errors = sum(1 for row in todo[:done] if field(row, "probe_status") == "error")
        error_rate = errors / done if done else 0.0
    print(f"done: {done} probed, {remaining} remaining, errors={errors} ({error_rate:.1%})", flush=True)
    if full_refresh and remaining:
        print("FAILED: incomplete full refresh; do not publish this refresh", flush=True)
        return 3
    if args.refresh_all and error_rate > args.max_error_rate:
        print(f"FAILED: error rate exceeds {args.max_error_rate:.0%}; do not publish this refresh", flush=True)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
