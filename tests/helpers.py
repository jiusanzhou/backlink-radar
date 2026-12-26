"""Shared fixtures for offline backlink-radar tests."""

import csv
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))


class NetworkAccessError(BaseException):
    """Escape production exception handlers when a test forgets to mock HTTP."""


class OfflineTestCase(unittest.TestCase):
    """Isolate filesystem effects and fail loudly on accidental network use."""

    def setUp(self):
        self._tempdir = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tempdir.name)
        self._urlopen = mock.patch(
            "urllib.request.urlopen",
            side_effect=NetworkAccessError("network access is forbidden in offline tests"),
        )
        self._urlopen.start()
        self._sleep = mock.patch("time.sleep")
        self._sleep.start()

    def tearDown(self):
        self._sleep.stop()
        self._urlopen.stop()
        self._tempdir.cleanup()

    def path(self, name: str) -> Path:
        return self.tmp / name

    def write_csv(self, path: Path, columns, rows):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", newline="", encoding="utf-8") as f:
            if rows and isinstance(rows[0], dict):
                writer = csv.DictWriter(f, fieldnames=columns, lineterminator="\n")
                writer.writeheader()
                writer.writerows(rows)
            else:
                writer = csv.writer(f, lineterminator="\n")
                writer.writerow(columns)
                writer.writerows(rows)
        return path

    def read_csv(self, path: Path):
        with path.open(newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))


def backlink_row(**overrides):
    row = {
        "score": "110",
        "host": "example.com",
        "target_site": "wuma.dev",
        "category": "launch",
        "fee": "free",
        "login": "none",
        "status": "live",
        "rel": "dofollow",
        "submit_url": "https://example.com/submit",
        "verified_date": "2026-12-24",
        "evidence_url": "https://example.com/wuma",
        "ai_related": "yes",
        "notes": "measured fixture",
    }
    row.update(overrides)
    return row


def candidate_row(**overrides):
    row = {
        "host": "candidate.example",
        "source": "issue",
        "added_date": "2026-12-24",
        "status": "pending",
        "suggested_category": "directory",
        "suggested_submit_url": "https://candidate.example/submit",
        "suggested_fee": "free",
        "suggested_login": "none",
        "notes": "fixture",
        "probe_status": "",
        "probe_http": "",
        "probe_title": "",
        "ai_signal": "",
        "submit_probe": "",
        "probed_date": "",
        "submit_http": "",
        "submit_title": "",
        "submit_lang": "",
        "submit_form": "",
        "probe_category": "",
        "probe_fee": "",
        "probe_login": "",
    }
    row.update(overrides)
    return row


ISSUE_BODY = """### 站点域名 / Host
Example.COM

### 提交入口 / Submit URL
https://example.com/submit

### 站点类型 / Category
directory

### 费用 / Fee
free

### 注册门槛 / Login
none

### 补充说明 / Additional notes
Observed directly
Second line without live evidence claims

### 声明 / Declaration
- [x] I observed this myself
- [x] Any submission was manual
- [x] I understand this is public
"""

MEASURED_ISSUE_BODY = """### 站点域名 / Host
Example.COM

### 目标站点 / Target site
https://wuma.dev

### 提交入口 / Submit URL
https://example.com/submit

### 站点类型 / Category
directory

### 费用 / Fee
free

### 注册门槛 / Login
none

### 实测状态 / Status
live

### 链接属性 / rel
dofollow

### 实测日期 / Verified date
2026-12-24

### 上线证据 URL / Evidence URL
https://example.com/wuma

### AI 相关性 / AI related
yes

### 回执与备注 / Receipt and notes
Observed the live link myself

### 声明 / Declaration
- [x] I measured this myself
- [x] I submitted manually
- [x] I understand this is public
"""
