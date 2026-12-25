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
                writer = csv.DictWriter(f, fieldnames=columns)
                writer.writeheader()
                writer.writerows(rows)
            else:
                writer = csv.writer(f)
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


ISSUE_BODY = """### Host / 域名
Example.COM

### Submit URL / 提交入口
https://example.com/submit

### Category / 类型
directory

### Fee / 费用
free

### Login / 注册门槛
none

### Evidence / 实测证据
2026-12-24: submitted
Live proof: https://example.com/wuma
rel=dofollow

### Declaration / 声明
- [x] I observed this myself
- [x] I submitted manually
"""
