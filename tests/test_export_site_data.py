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
            candidate_row(host="reachable.example", probe_status="ok", probe_http="200", submit_probe="https://reachable.example/submit", ai_signal="yes", probed_date="2026-12-24"),
            candidate_row(host="dead.example", probe_status="dead", probe_http="404", probed_date="2026-12-23"),
            candidate_row(host="review.example", probe_status="ok", probe_http="200", probed_date="2026-12-22"),
        ])
        snapshot = exporter.build_snapshot(backlinks, candidates)
        self.assertEqual(snapshot["schema_version"], 3)
        self.assertEqual([row["host"] for row in snapshot["records"]], ["alpha.example", "zeta.example"])
        self.assertEqual([row["score"] for row in snapshot["records"]], [110, 65])
        self.assertEqual([row["host"] for row in snapshot["candidate_records"]], ["reachable.example"])
        self.assertEqual(snapshot["candidates"]["total"], 3)
        self.assertEqual(snapshot["candidates"]["reachable"], 2)
        self.assertEqual(snapshot["candidates"]["submit_entry"], 1)
        self.assertEqual(snapshot["candidates"]["eligible"], 1)
        self.assertEqual(snapshot["candidates"]["withheld"], 2)
        self.assertEqual(snapshot["candidates"]["ai_submit"], 1)
        self.assertEqual(snapshot["snapshots"], {"measured": "2026-12-24", "candidates": "2026-12-24", "candidates_oldest": "2026-12-22"})
        self.assertEqual(snapshot["max_score"], 110)
        self.assertEqual(snapshot["tier_threshold"], 60)
        self.assertEqual(len(snapshot["formula"]), 7)
        self.assertEqual(len(snapshot["candidate_formula"]), 5)
        self.assertEqual(snapshot["candidate_max_score"], 65)
        self.assertEqual(snapshot["candidate_score_version"], "candidate-priority:v1")
        self.assertEqual(snapshot["candidate_records"][0]["submission_priority"], {"score": 22, "observed": 2, "total": 5})
        self.assertNotIn("score", {key: value for key, value in snapshot["candidate_records"][0].items() if key != "submission_priority"})

    def test_candidate_priority_uses_probe_fields_not_suggestions(self):
        candidates = self.candidates([candidate_row(
            host="signals.example", probe_status="ok", probe_http="200",
            submit_probe="https://signals.example/submit", probed_date="2026-12-24",
            suggested_category="launch", suggested_fee="free", suggested_login="none",
            probe_title="General notes", submit_title="Submit your tool", submit_http="200",
            submit_lang="en", submit_form="yes", probe_category="directory",
            probe_fee="paid", probe_login="account", ai_signal="no",
        )])
        snapshot = exporter.build_snapshot(self.backlinks([]), candidates)
        row = snapshot["candidate_records"][0]
        self.assertEqual(row["submission_priority"], {"score": 30, "observed": 5, "total": 5})
        self.assertEqual(row["suggested_category"], "launch")
        self.assertEqual(row["probe_category"], "directory")
        self.assertEqual(row["submit_form"], "yes")

    def test_empty_inputs_have_no_dates_or_division_inputs(self):
        snapshot = exporter.build_snapshot(self.backlinks([]), self.candidates([]))
        self.assertEqual(snapshot["records"], [])
        self.assertEqual(snapshot["candidate_records"], [])
        self.assertEqual(snapshot["summary"]["total"], 0)
        self.assertEqual(snapshot["candidates"]["total"], 0)
        self.assertEqual(snapshot["snapshots"], {"measured": None, "candidates": None, "candidates_oldest": None})

    def test_only_eligible_candidate_public_fields_cross_the_boundary(self):
        secret = "candidate-sentinel-7f3b"
        valid = candidate_row(
            host="valid.example", source=secret, notes=secret,
            suggested_submit_url="https://valid.example/ignored", probe_status="ok",
            submit_probe="https://valid.example/submit", probed_date="2026-12-24",
        )
        invalid = candidate_row(
            host=f"{secret}.example", suggested_submit_url=f"https://{secret}.example/submit",
            notes=f"private notes {secret}", probe_title=f"private title {secret}",
        )
        skipped = candidate_row(host="skipped.example", status="skipped", probe_status="ok", submit_probe="https://skipped.example/submit")
        snapshot = exporter.build_snapshot(self.backlinks([backlink_row()]), self.candidates([valid, invalid, skipped]))
        assets = exporter.build_assets(snapshot)
        for content in assets.values():
            self.assertNotIn(secret, content)
        self.assertEqual(snapshot["candidate_records"][0]["submit_probe"], "https://valid.example/submit")
        self.assertNotIn("status", snapshot["candidate_records"][0])
        self.assertNotIn("source", snapshot["candidate_records"][0])
        self.assertNotIn("notes", snapshot["candidate_records"][0])
        self.assertEqual(snapshot["candidates"]["eligible"], 1)
        self.assertIn("Eligible candidates: 1 of 3", assets[exporter.LLMS_TXT])

    def test_json_assets_and_static_documents_are_deterministic(self):
        snapshot = exporter.build_snapshot(self.backlinks([backlink_row()]), self.candidates([candidate_row()]))
        assets = exporter.build_assets(snapshot)
        self.assertEqual(assets[exporter.DATA_JSON], assets[exporter.PUBLIC_JSON])
        second = exporter.build_assets(exporter.build_snapshot(self.path("backlinks.csv"), self.path("candidates.csv")))
        self.assertEqual(assets, second)
        self.assertEqual(json.loads(assets[exporter.DATA_JSON])["records"][0]["host"], "example.com")

    def test_check_detects_stale_and_missing_assets_without_repairing(self):
        json_path = self.path("site/data/radar.json")
        public_json = self.path("site/public/backlinks.json")
        llms_path = self.path("site/public/llms.txt")
        source_skill = self.path("source-skill.md")
        source_protocol = self.path("source-protocol.md")
        source_skill.write_text("skill\n", encoding="utf-8")
        source_protocol.write_text("protocol\n", encoding="utf-8")
        patches = [
            mock.patch.object(exporter, "ROOT", self.tmp),
            mock.patch.object(exporter, "BACKLINKS", self.backlinks([backlink_row()])),
            mock.patch.object(exporter, "CANDIDATES", self.candidates([candidate_row()])),
            mock.patch.object(exporter, "FLOWS", self.path("no-flows")),
            mock.patch.object(exporter, "SKILL", source_skill),
            mock.patch.object(exporter, "PROTOCOL", source_protocol),
            mock.patch.object(exporter, "DATA_JSON", json_path),
            mock.patch.object(exporter, "PUBLIC_JSON", public_json),
            mock.patch.object(exporter, "LLMS_TXT", llms_path),
            mock.patch.object(exporter, "PUBLIC_SKILL", self.path("site/public/skill/SKILL.md")),
            mock.patch.object(exporter, "PUBLIC_PROTOCOL", self.path("site/public/agent-protocol.md")),
            mock.patch.object(exporter, "PUBLIC_FLOWS", self.path("site/public/flows")),
        ]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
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
        stale_flow = self.path("site/public/flows/stale.example.json")
        stale_flow.parent.mkdir(parents=True, exist_ok=True)
        stale_flow.write_text("{}\n", encoding="utf-8")
        with mock.patch.object(sys, "argv", ["export_site_data.py", "--check"]), redirect_stdout(io.StringIO()):
            self.assertEqual(exporter.main(), 1)
        self.assertTrue(stale_flow.exists())
        with mock.patch.object(sys, "argv", ["export_site_data.py"]), redirect_stdout(io.StringIO()):
            self.assertEqual(exporter.main(), 0)
        self.assertFalse(stale_flow.exists())
        with mock.patch.object(sys, "argv", ["export_site_data.py", "--check"]), redirect_stdout(io.StringIO()):
            self.assertEqual(exporter.main(), 0)

    def test_atomic_asset_write_preserves_existing_file(self):
        path = self.path("radar.json")
        path.write_text("original\n", encoding="utf-8")
        with mock.patch.object(exporter.os, "replace", side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                exporter._write_atomic(path, "new\n")
        self.assertEqual(path.read_text(encoding="utf-8"), "original\n")
        self.assertEqual(list(self.tmp.glob("radar.json.*")), [])
