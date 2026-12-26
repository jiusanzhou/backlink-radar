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
    submit_http    final HTTP status from the submission-entry fetch
    submit_title   <title> text from the entry, trimmed to 120 chars
    submit_lang    normalized html lang token from the entry
    submit_form    yes/no/"" for a static form in the fetched HTML
    probe_category explicit directory/launch/profile/comment text signal
    probe_fee      free/free_upsell/paid text signal, or "" when unknown
    probe_login    none/email/account text/form signal, or "" when unknown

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
    python3 scripts/triage.py --backfill-only  # offline: infer missing categories from saved titles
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
from html.parser import HTMLParser
from pathlib import Path
from urllib import robotparser
from urllib.parse import urldefrag, urljoin, urlsplit

from candidate_score import infer_category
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
ACCOUNT_HINTS = re.compile(
    r"(sign|log) ?in to (submit|continue)|create (an )?account to|"
    r"(?<!no )(?:account|registration) required|需要.{0,8}(账号|账户)|注册后.{0,8}提交|登录后.{0,8}提交",
    re.I,
)
EMAIL_HINTS = re.compile(
    r"(verify|confirm) your email|email (verification|confirmation) required|邮箱验证|验证.{0,8}邮箱",
    re.I,
)
NO_ACCOUNT_HINTS = re.compile(
    r"no (registration|account|sign[- ]?up)( is)? required|"
    r"without (registration|creating an account)|免注册|无需.{0,8}(账号|账户|登录)",
    re.I,
)
PAID_HINTS = re.compile(
    r"paid (submission|listing)|submission (fee|cost)|payment required|pay to submit|"
    r"paid only|requires payment|付费提交|支付.{0,8}提交",
    re.I,
)
FREE_HINTS = re.compile(
    r"free (submission|listing)|submit( your [a-z]+)? for free|free to submit|免费提交",
    re.I,
)
UPSELL_HINTS = re.compile(
    r"featured (listing|submission)|promoted listing|premium (listing|plan)|"
    r"paid (upgrade|promotion)|推广|置顶",
    re.I,
)
PROBE_FIELDS = (
    "probe_status", "probe_http", "probe_title", "ai_signal", "submit_probe", "probed_date",
    "submit_http", "submit_title", "submit_lang", "submit_form",
    "probe_category", "probe_fee", "probe_login",
)


def fetch(url: str) -> tuple[int, str]:
    """GET a public URL with bounded responses and validated redirects."""
    return bounded_fetch(url, UA)


class SubmissionPageParser(HTMLParser):
    """Collect bounded structural signals without executing page content."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lang = ""
        self.has_form = False
        self.has_password = False
        self._form_depth = 0
        self._ignored_depth = 0
        self._text = []
        self._text_length = 0

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "html" and not self.lang:
            self.lang = attributes.get("lang", "").strip().lower()[:35]
        if tag in ("script", "style"):
            self._ignored_depth += 1
        if tag == "form":
            self.has_form = True
            self._form_depth += 1
        if tag == "input" and self._form_depth and attributes.get("type", "").lower() == "password":
            self.has_password = True

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self._ignored_depth:
            self._ignored_depth -= 1
        if tag == "form" and self._form_depth:
            self._form_depth -= 1

    def handle_data(self, data):
        if not self._ignored_depth and self._text_length < 100000:
            self._text.append(data)
            self._text_length += len(data)

    def visible_text(self) -> str:
        return re.sub(r"\s+", " ", " ".join(self._text)).strip()[:100000]


def page_signals(html: str, homepage_title: str = "") -> dict:
    parser = SubmissionPageParser()
    parser.feed(html)
    parser.close()
    title = extract_title(html)
    text = parser.visible_text()
    account = parser.has_password or bool(ACCOUNT_HINTS.search(text))
    email = bool(EMAIL_HINTS.search(text))
    no_account = bool(NO_ACCOUNT_HINTS.search(text))
    login = "account" if account else "email" if email else "none" if no_account else ""

    paid = bool(PAID_HINTS.search(text))
    free = bool(FREE_HINTS.search(text))
    upsell = bool(UPSELL_HINTS.search(text))
    fee = "paid" if paid else "free_upsell" if free and upsell else "free" if free else ""
    lang = parser.lang if re.fullmatch(r"[a-z0-9-]{1,35}", parser.lang) else ""
    return {
        "submit_title": title,
        "submit_lang": lang,
        "submit_form": "yes" if parser.has_form else "no" if html.strip() else "",
        "probe_category": infer_category(homepage_title, title),
        "probe_fee": fee,
        "probe_login": login,
    }


def robots_rules(host: str):
    """Fetch robots.txt once with a hard timeout (robotparser.read() has none)."""
    status, body = fetch(f"https://{host}/robots.txt")
    if status != 200 or not body:
        return None
    parser = robotparser.RobotFileParser()
    parser.parse(body.splitlines())
    return parser


def robots_allows(host: str, path: str = "/", rules=None) -> bool:
    if rules is None:
        rules = robots_rules(host)
    if rules is None:
        return True  # no/broken robots.txt -> default allow
    try:
        return rules.can_fetch(UA, path)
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
        "submit_http": "", "submit_title": "", "submit_lang": "", "submit_form": "",
        "probe_category": "", "probe_fee": "", "probe_login": "",
    }
    today = datetime.date.today().isoformat()

    def complete(status: str) -> dict:
        out["probe_status"] = status
        out["probed_date"] = today
        return out

    rules = robots_rules(host)
    if not robots_allows(host, "/", rules):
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
        parsed = urlsplit(link)
        entry_path = parsed.path or "/"
        if parsed.query:
            entry_path += f"?{parsed.query}"
        if not robots_allows(host, entry_path, rules):
            return complete("ok")
        submit_status, submit_html = fetch(link)
        out["submit_http"] = str(submit_status)
        if submit_status in (408, 429) or submit_status >= 500 or submit_status == 0:
            return complete("error")
        if submit_status and submit_status < 400:
            out["submit_probe"] = link
            out.update(page_signals(submit_html, out["probe_title"]))
    return complete("ok")


def backfill_categories(rows: list[dict]) -> int:
    """Fill only blank categories from cached titles, without network access."""
    changed = 0
    for row in rows:
        if field(row, "probe_category"):
            continue
        category = infer_category(field(row, "probe_title"), field(row, "submit_title"))
        if category:
            row["probe_category"] = category
            changed += 1
    return changed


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
    ap.add_argument("--backfill-only", action="store_true", help="offline: fill missing categories from saved titles and exit")
    args = ap.parse_args()
    if args.resume_refresh and (not args.refresh_all or args.host):
        ap.error("--resume-refresh requires --refresh-all and cannot be combined with --host")
    if args.backfill_only and (
        args.host or args.retry_errors or args.refresh_all or args.resume_refresh
        or args.limit or args.max_seconds
    ):
        ap.error("--backfill-only cannot be combined with network probe options")
    today = datetime.date.today().isoformat()

    with CANDIDATES.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames or []
        rows = list(reader)

    fields_added = False
    for column in PROBE_FIELDS:
        if column not in fieldnames:
            fieldnames.append(column)
            fields_added = True

    if args.backfill_only:
        backfilled = backfill_categories(rows)
        if backfilled or fields_added:
            save_rows(rows, fieldnames)
        print(f"backfill: {backfilled} categories inferred from saved titles; no network requests", flush=True)
        return 0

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
