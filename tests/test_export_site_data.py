import io
import json
import sys
from contextlib import redirect_stdout
from unittest import mock

from helpers import OfflineTestCase, backlink_row, candidate_row
import export_site_data as exporter
from validate import BL_COLUMNS, CAND_COLUMNS


class ExportSiteDataTests(OfflineTestCase):
    def backlinks(self, rows):
        return self.write_csv(self.path("backlinks.csv"), BL_COLUMNS, rows)

    def candidates(self, rows):
        return self.write_csv(self.path("candidates.csv"), CAND_COLUMNS, rows)

    def test_snapshot_recomputes_scores_sorts_and_aggregates(self):
        backlinks = self.backlinks([
            backlink_row(host="zeta.example", status="submitted", rel="", evidence_url="", score="999"),
            backlink_row(host="alpha.example", score="1"),
        ])
        candidates = self.candidates([
            candidate_row(
                host="reachable.example", probe_status="ok", probe_http="200",
                submit_probe="https://reachable.example/submit", ai_signal="yes", probed_date="2026-12-24",
            ),
            candidate_row(host="dead.example", probe_status="dead", probe_http="404", probed_date="2026-12-23"),
            candidate_row(host="review.example", probe_status="ok", probe_http="200", probed_date="2026-12-22"),
        ])

        snapshot = exporter.build_snapshot(backlinks, candidates)

        self.assertEqual(snapshot["schema_version"], 1)
        self.assertEqual([row["host"] for row in snapshot["records"]], ["alpha.example", "zeta.example"])
        self.assertEqual([row["score"] for row in snapshot["records"]], [110, 65])
        self.assertEqual(snapshot["summary"]["live"], 1)
        self.assertEqual(snapshot["summary"]["submitted"], 1)
        self.assertEqual(snapshot["candidates"]["total"], 3)
        self.assertEqual(snapshot["candidates"]["reachable"], 2)
        self.assertEqual(snapshot["candidates"]["submit_entry"], 1)
        self.assertEqual(snapshot["candidates"]["ai_submit"], 1)
        self.assertEqual(snapshot["snapshots"], {"measured": "2026-12-24", "candidates": "2026-12-24"})
        self.assertEqual(snapshot["max_score"], 110)
        self.assertEqual(snapshot["tier_threshold"], 60)
        self.assertEqual(len(snapshot["formula"]), 7)

    def test_empty_inputs_have_no_dates_or_division_inputs(self):
        snapshot = exporter.build_snapshot(self.backlinks([]), self.candidates([]))
        self.assertEqual(snapshot["records"], [])
        self.assertEqual(snapshot["summary"]["total"], 0)
        self.assertEqual(snapshot["candidates"]["total"], 0)
        self.assertEqual(snapshot["snapshots"], {"measured": None, "candidates": None})

    def test_candidate_row_data_never_leaks_into_public_assets(self):
        secret = "candidate-sentinel-7f3b"
        candidate = candidate_row(
            host=f"{secret}.example",
            suggested_submit_url=f"https://{secret}.example/submit",
            notes=f"private notes {secret}",
            probe_title=f"private title {secret}",
        )
        snapshot = exporter.build_snapshot(self.backlinks([backlink_row()]), self.candidates([candidate]))
        assets = exporter.build_assets(snapshot)
        for content in assets.values():
            self.assertNotIn(secret, content)
        self.assertIn('"total": 1', assets[exporter.DATA_JSON])
        self.assertIn("Candidate queue: 1", assets[exporter.LLMS_TXT])

    def test_check_detects_stale_and_missing_assets_without_repairing(self):
        json_path = self.path("site/data/radar.json")
        llms_path = self.path("site/public/llms.txt")
        with mock.patch.object(exporter, "ROOT", self.tmp), mock.patch.object(
            exporter, "BACKLINKS", self.backlinks([backlink_row()])
        ), mock.patch.object(
            exporter, "CANDIDATES", self.candidates([candidate_row()])
        ), mock.patch.object(exporter, "DATA_JSON", json_path), mock.patch.object(
            exporter, "LLMS_TXT", llms_path
        ):
            with mock.patch.object(sys, "argv", ["export_site_data.py"]):
                self.assertEqual(exporter.main(), 0)

            json_path.write_text("stale\n", encoding="utf-8")
            with mock.patch.object(sys, "argv", ["export_site_data.py", "--check"]), redirect_stdout(io.StringIO()):
                self.assertEqual(exporter.main(), 1)
            self.assertEqual(json_path.read_text(encoding="utf-8"), "stale\n")

            llms_path.unlink()
            with mock.patch.object(sys, "argv", ["export_site_data.py", "--check"]), redirect_stdout(io.StringIO()):
                self.assertEqual(exporter.main(), 1)
            self.assertFalse(llms_path.exists())

    def test_json_serialization_is_deterministic(self):
        snapshot = exporter.build_snapshot(self.backlinks([backlink_row()]), self.candidates([candidate_row()]))
        first = exporter.build_assets(snapshot)[exporter.DATA_JSON]
        second = exporter.build_assets(exporter.build_snapshot(
            self.path("backlinks.csv"), self.path("candidates.csv")
        ))[exporter.DATA_JSON]
        self.assertEqual(first, second)
        self.assertEqual(json.loads(first)["records"][0]["host"], "example.com")
