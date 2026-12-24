import io
import sys
from contextlib import redirect_stdout
from unittest import mock

from helpers import OfflineTestCase, backlink_row
import score
from validate import BL_COLUMNS


class ScoreTests(OfflineTestCase):
    def run_cli(self, rows, *args):
        path = self.write_csv(self.path("backlinks.csv"), BL_COLUMNS, rows)
        output = io.StringIO()
        with mock.patch.object(score, "CSV_PATH", path), mock.patch.object(
            sys, "argv", ["score.py", *args]
        ), redirect_stdout(output):
            result = score.main()
        return result, output.getvalue()

    def test_known_row_scores_110(self):
        self.assertEqual(score.score_row(backlink_row()), 110)

    def test_missing_ai_related_does_not_add_topic_points(self):
        row = backlink_row()
        del row["ai_related"]
        self.assertEqual(score.score_row(row), 98)

    def test_audit_distinguishes_missing_invalid_and_mismatched_scores(self):
        rows = [
            backlink_row(host="missing.example", score=""),
            backlink_row(host="invalid.example", score="not-a-number"),
            backlink_row(host="wrong.example", score="1"),
        ]
        errors = score.audit_scores(rows)
        self.assertEqual(len(errors), 3)
        self.assertIn("MISSING missing.example", errors[0])
        self.assertIn("INVALID invalid.example", errors[1])
        self.assertIn("MISMATCH wrong.example", errors[2])
        self.assertTrue(all(row["_computed"] == 110 for row in rows))

    def test_check_rejects_empty_and_non_integer_scores_without_traceback(self):
        result, output = self.run_cli([backlink_row(score="")], "--check")
        self.assertEqual(result, 1)
        self.assertIn("MISSING", output)

        result, output = self.run_cli([backlink_row(score="1.5")], "--check")
        self.assertEqual(result, 1)
        self.assertIn("INVALID", output)

    def test_normal_mode_still_recomputes_a_bad_stored_score(self):
        result, output = self.run_cli([backlink_row(score="garbage")])
        self.assertEqual(result, 0)
        self.assertIn("110", output)
        self.assertIn("example.com", output)

    def test_valid_stored_score_passes(self):
        result, output = self.run_cli([backlink_row()], "--check")
        self.assertEqual(result, 0)
        self.assertIn("OK: all 1", output)
