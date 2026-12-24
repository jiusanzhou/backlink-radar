import datetime
import io
import sys
from contextlib import redirect_stdout
from unittest import mock

from helpers import ISSUE_BODY, OfflineTestCase, candidate_row
import intake
from validate import CAND_COLUMNS


class IntakeTests(OfflineTestCase):
    def setUp(self):
        super().setUp()
        self.data = self.tmp / "data"
        self.data.mkdir()
        self.candidates = self.data / "candidates.csv"
        self.backlinks = self.data / "backlinks.csv"

    def run_intake(self, body=ISSUE_BODY, *args):
        output = io.StringIO()
        with mock.patch.object(intake, "ROOT", self.tmp), mock.patch.object(
            intake, "CANDIDATES", self.candidates
        ), mock.patch.object(intake, "BACKLINKS", self.backlinks), mock.patch.object(
            sys, "stdin", io.StringIO(body)
        ), mock.patch.object(sys, "argv", ["intake.py", "--issue", "42", *args]), redirect_stdout(output):
            result = intake.main()
        return result, output.getvalue()

    def test_complete_issue_writes_all_columns_and_preserves_multiline_evidence(self):
        result, output = self.run_intake()
        self.assertEqual(result, 0, output)
        rows = self.read_csv(self.candidates)
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(list(row), CAND_COLUMNS)
        self.assertTrue(all(value is not None for value in row.values()))
        self.assertEqual(row["host"], "example.com")
        self.assertEqual(row["suggested_category"], "directory")
        self.assertEqual(row["suggested_fee"], "free")
        self.assertEqual(row["suggested_login"], "none")
        self.assertIn("issue #42", row["notes"])
        self.assertIn("Live proof: https://example.com/wuma\nrel=dofollow", row["notes"])
        for column in CAND_COLUMNS[9:]:
            self.assertEqual(row[column], "")

    def test_dry_run_does_not_create_file(self):
        result, output = self.run_intake(ISSUE_BODY, "--dry-run")
        self.assertEqual(result, 0)
        self.assertIn("dry run", output)
        self.assertFalse(self.candidates.exists())

    def test_invalid_url_does_not_write(self):
        body = ISSUE_BODY.replace("https://example.com/submit", "https://")
        result, output = self.run_intake(body)
        self.assertEqual(result, 1)
        self.assertIn("invalid submit URL", output)
        self.assertFalse(self.candidates.exists())

    def test_duplicate_host_is_normalized_and_skipped(self):
        self.write_csv(self.candidates, CAND_COLUMNS, [candidate_row(host="www.example.com.")])
        result, output = self.run_intake()
        self.assertEqual(result, 0)
        self.assertIn("SKIP", output)
        self.assertEqual(len(self.read_csv(self.candidates)), 1)

    def test_unknown_enums_become_empty_and_declaration_is_all_or_warning(self):
        body = ISSUE_BODY.replace("directory", "unknown").replace("free", "unknown").replace("none", "unknown")
        body = body.replace("- [x] I submitted manually", "- [ ] I submitted manually")
        fields = intake.parse_issue_body(body)
        self.assertFalse(fields["declared"])
        result, output = self.run_intake(body)
        self.assertEqual(result, 0)
        self.assertIn("WARNING", output)
        row = self.read_csv(self.candidates)[0]
        self.assertEqual(row["suggested_category"], "")
        self.assertEqual(row["suggested_fee"], "")
        self.assertEqual(row["suggested_login"], "")

    def test_builder_accepts_injected_date(self):
        fields = intake.parse_issue_body(ISSUE_BODY)
        row = intake.build_candidate_row(fields, issue_number=7, today=datetime.date(2026, 1, 2))
        self.assertEqual(row["added_date"], "2026-01-02")
        self.assertEqual(len(row), 15)
