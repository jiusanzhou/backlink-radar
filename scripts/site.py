#!/usr/bin/env python3
"""backlink-radar static site generator.

Generates site/dist/index.html (+ robots.txt, llms.txt) from
data/backlinks.csv and data/candidates.csv. The site shows the
measured rows and aggregate queue statistics only — candidate host
names are never published (they await the go-public decision).

Design rule: clean, information-first, no framework, single HTML file.

    python3 scripts/site.py          # generate into site/dist
    python3 scripts/site.py --check  # exit 1 if site/dist is stale
"""

from __future__ import annotations

import csv
import datetime
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKLINKS = ROOT / "data" / "backlinks.csv"
CANDIDATES = ROOT / "data" / "candidates.csv"
DIST = ROOT / "site" / "dist"

from score import score_row  # noqa: E402


def esc(s: str) -> str:
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def badge(status: str) -> str:
    cls = {"live": "b-live", "submitted": "b-sub", "dead": "b-dead"}.get(status, "b-dead")
    return f'<span class="badge {cls}">{esc(status)}</span>'


def render_rows() -> tuple[list[dict], datetime.date]:
    with BACKLINKS.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["_score"] = score_row(r)
    latest = max(datetime.date.fromisoformat(r["verified_date"]) for r in rows)
    return rows, latest


def render_stats() -> tuple[dict, datetime.date]:
    with CANDIDATES.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    stats = {
        "total": len(rows),
        "alive": sum(1 for r in rows if r["probe_status"] == "ok"),
        "submit_entry": sum(1 for r in rows if r["submit_probe"]),
        "ai_submit": sum(1 for r in rows if r["submit_probe"] and r["ai_signal"] == "yes"),
        "pending": sum(1 for r in rows if r["status"] == "pending"),
    }
    dates = [r["probed_date"] for r in rows if r.get("probed_date")]
    probed = max(datetime.date.fromisoformat(d) for d in dates) if dates else datetime.date.today()
    return stats, probed


def build_html(rows: list[dict], latest: datetime.date, q: dict, probed: datetime.date) -> str:
    live_n = sum(1 for r in rows if r["status"] == "live")
    sub_n = sum(1 for r in rows if r["status"] == "submitted")

    cats = [("launch", "Launch boards"), ("directory", "Directories"),
            ("profile", "Profile pages"), ("comment", "Comment backlinks")]
    table_blocks = []
    for cat, title in cats:
        cat_rows = sorted((r for r in rows if r["category"] == cat),
                          key=lambda r: (-r["_score"], r["host"]))
        if not cat_rows:
            continue
        trs = []
        for r in cat_rows:
            host_cell = (f'<a href="{esc(r["submit_url"])}">{esc(r["host"])}</a>'
                         if r["submit_url"] else esc(r["host"]))
            ev = (f'<a href="{esc(r["evidence_url"])}">evidence</a>'
                  if r["evidence_url"] else "—")
            rel = esc(r["rel"]) if r["rel"] else "—"
            trs.append(
                f"<tr><td class='num'>{r['_score']}</td><td>{host_cell}</td>"
                f"<td>{esc(r['fee'])}</td><td>{esc(r['login'])}</td><td>{badge(r['status'])}</td>"
                f"<td>{rel}</td><td>{esc(r['verified_date'])}</td><td>{ev}</td></tr>"
            )
        table_blocks.append(
            f"<h3>{title}</h3><table><thead><tr><th>Score</th><th>Host</th><th>Fee</th>"
            f"<th>Login</th><th>Status</th><th>rel</th><th>Verified</th><th>Evidence</th></tr></thead>"
            f"<tbody>{''.join(trs)}</tbody></table>"
        )
    tables = "\n".join(table_blocks)

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>backlink-radar — a living, measured database of backlink sites</title>
<meta name="description" content="Backlink targets with scores computed from real, verified submissions. Measured, scored, monitored.">
<link rel="stylesheet" href="/style.css">
</head>
<body>
<main>
<header>
<h1>backlink-radar</h1>
<p class="tag">A living, measured database of backlink sites.
<span class="zh">实测 · 打分 · 监测</span></p>
<p class="meta">Every row comes from a real submission. Unlicensed data is never copied in;
rows without evidence are never accepted. Scores are recomputed from raw fields with a
<a href="#formula">published formula</a> and evolve with verification state.</p>
<p class="stats"><strong>{len(rows)}</strong> measured
· <strong>{live_n}</strong> live
· <strong>{sub_n}</strong> pending review
· queue: <strong>{q['total']}</strong> candidates ({q['alive']} alive,
{q['submit_entry']} with a discovered submit entry, {q['ai_submit']} AI-related)</p>
</header>

<section>
<h2>The measured list</h2>
{tables}
<p class="meta">Data last verified {latest.isoformat()} · queue last probed {probed.isoformat()}</p>
</section>

<section>
<h2 id="formula">Scoring formula</h2>
<table class="formula">
<thead><tr><th>Dimension</th><th>Value → points</th></tr></thead>
<tbody>
<tr><td>Category</td><td>launch 30 · directory 20 · profile 10 · comment 2</td></tr>
<tr><td>Status</td><td>live 25 · submitted/dead 0</td></tr>
<tr><td>rel (measured)</td><td>dofollow 20 · nofollow 5 · unverified 0</td></tr>
<tr><td>Submit entry</td><td>public entry point exists 10</td></tr>
<tr><td>Login barrier</td><td>none 8 · email verification 4 · account 0</td></tr>
<tr><td>AI-tools related</td><td>yes 12</td></tr>
<tr><td>Fee</td><td>free 5 · free_upsell 3 · paid 0</td></tr>
</tbody>
</table>
<p class="meta">Max 110. ≥60 is first tier. A submitted row that turns live with a measured
dofollow link rises accordingly.</p>
</section>

<footer>
<p>Discipline: submissions are manual, spaced out, never bulk — and so is everything we publish.
No guarantee of indexing or rankings; the score is our own prioritization.</p>
</footer>
</main>
</body>
</html>
"""


def build_css() -> str:
    return """/* backlink-radar — clean, information-first. No framework. */
* { box-sizing: border-box; }
body { margin: 0; background: #fff; color: #111;
  font: 16px/1.6 -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC",
  "Helvetica Neue", Arial, sans-serif; }
main { max-width: 860px; margin: 0 auto; padding: 48px 20px 72px; }
header h1 { font-size: 28px; font-weight: 700; letter-spacing: -0.5px; margin: 0 0 4px; }
.tag { font-size: 17px; color: #333; margin: 0 0 10px; }
.tag .zh { color: #666; margin-left: 10px; font-size: 14px; }
.meta { color: #555; font-size: 14px; max-width: 68ch; }
.stats { margin: 14px 0 0; font-size: 15px; }
.stats strong { color: #0a7d33; }
section { margin-top: 44px; }
h2 { font-size: 20px; margin: 0 0 14px; font-weight: 650; letter-spacing: -0.2px; }
h3 { font-size: 15px; margin: 20px 0 8px; color: #444; font-weight: 600;
  text-transform: uppercase; letter-spacing: 0.4px; }
table { width: 100%; border-collapse: collapse; font-size: 14.5px; }
th, td { text-align: left; padding: 7px 10px; border-bottom: 1px solid #e8e8e8; }
th { color: #777; font-weight: 600; font-size: 12.5px; text-transform: uppercase;
  letter-spacing: 0.4px; border-bottom: 1.5px solid #ccc; }
td.num { font-variant-numeric: tabular-nums; font-weight: 650; color: #0a7d33; }
td a { color: #0b57cf; text-decoration: none; }
td a:hover { text-decoration: underline; }
.badge { font-size: 12px; padding: 2px 8px; border-radius: 999px; white-space: nowrap; }
.b-live { background: #e6f6ec; color: #0a7d33; }
.b-sub { background: #fdf1dd; color: #8a5a00; }
.b-dead { background: #f0f0f0; color: #666; }
table.formula td:last-child { color: #333; }
footer { margin-top: 48px; border-top: 1px solid #e8e8e8; padding-top: 16px; }
footer p { color: #777; font-size: 13.5px; margin: 0; }
@media (max-width: 640px) {
  th, td { padding: 6px 6px; font-size: 13px; }
  main { padding: 32px 14px 56px; }
}
"""


def main() -> int:
    check_only = "--check" in sys.argv
    rows, latest = render_rows()
    q, probed = render_stats()
    html = build_html(rows, latest, q, probed)

    if check_only:
        current = (DIST / "index.html").read_text(encoding="utf-8") if (DIST / "index.html").exists() else ""
        if current != html:
            print("site/dist is out of date — run scripts/site.py")
            return 1
        print("OK: site/dist matches the data")
        return 0

    DIST.mkdir(parents=True, exist_ok=True)
    (DIST / "index.html").write_text(html, encoding="utf-8")
    (DIST / "style.css").write_text(build_css(), encoding="utf-8")
    (DIST / "robots.txt").write_text("User-agent: *\nAllow: /\n", encoding="utf-8")
    (DIST / "llms.txt").write_text(
        "# backlink-radar\n\n"
        "A living, measured database of backlink sites. Every row comes from a real "
        "submission: measured fee/login/rel, reproducible scores, weekly drift checks. "
        "Static snapshot of the data; the full database lives in its git repository.\n\n"
        f"- Home: https://radar.zoe.im\n"
        f"- Measured rows: {len(rows)} (live: {sum(1 for r in rows if r['status'] == 'live')})\n"
        f"- Scoring formula: https://radar.zoe.im/#formula\n",
        encoding="utf-8",
    )
    print(f"site generated: {DIST.relative_to(ROOT)} (index.html, style.css, robots.txt, llms.txt)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
