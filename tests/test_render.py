import io
import sys
from contextlib import redirect_stdout
from unittest import mock

from helpers import OfflineTestCase, backlink_row, candidate_row
import render
from validate import BL_COLUMNS, CAND_COLUMNS


class RenderTests(OfflineTestCase):
    def setUp(self):
        super().setUp()
        self.csv = self.write_csv(self.path("backlinks.csv"), BL_COLUMNS, [
            backlink_row(category=" Launch ", host="example.com"),
        ])
        self.candidates = self.write_csv(self.path("candidates.csv"), CAND_COLUMNS, [
            candidate_row(host="candidate.example"),
        ])
        self.readme = self.path("README.md")
        self.chinese_readme = self.path("README.zh-CN.md")
        content = (
            "before\n" + render.BEGIN + "\nold table\n" + render.END
            + "\nmiddle\n" + render.CAND_BEGIN + "\nold stats\n" + render.CAND_END + "\nafter\n"
        )
        self.readme.write_text(content, encoding="utf-8")
        self.chinese_readme.write_text(content, encoding="utf-8")

    def run_main(self, *args):
        output = io.StringIO()
        with mock.patch.object(render, "CSV_PATH", self.csv), mock.patch.object(
            render, "CANDIDATES_PATH", self.candidates
        ), mock.patch.object(render, "README_PATHS", (self.readme, self.chinese_readme)), mock.patch.object(
            sys, "argv", ["render.py", *args]
        ), redirect_stdout(output):
            result = render.main()
        return result, output.getvalue()

    def test_category_normalization_and_candidate_stats(self):
        with mock.patch.object(render, "CSV_PATH", self.csv), mock.patch.object(
            render, "CANDIDATES_PATH", self.candidates
        ):
            table = render.render_table()
            stats = render.render_candidates_stats()
            english_stats = render.render_candidates_stats(language="en")
            chinese_stats = render.render_candidates_stats(language="zh")
        self.assertIn("### Launch boards", table)
        self.assertIn("example.com", table)
        self.assertIn("Candidate queue: **1** hosts", stats)
        self.assertIn("pending: 1", stats)
        self.assertNotIn("候选池", english_stats)
        self.assertNotIn("Candidate queue", chinese_stats)

    def test_check_detects_stale_then_generation_repairs_it(self):
        result, _ = self.run_main("--check")
        self.assertEqual(result, 1)
        result, _ = self.run_main()
        self.assertEqual(result, 0)
        self.assertIn("### Launch boards", self.readme.read_text(encoding="utf-8"))
        self.assertIn("Candidate queue", self.readme.read_text(encoding="utf-8"))
        self.assertIn("候选池", self.chinese_readme.read_text(encoding="utf-8"))
        self.assertNotIn("Candidate queue", self.chinese_readme.read_text(encoding="utf-8"))
        result, output = self.run_main("--check")
        self.assertEqual(result, 0, output)

    def test_missing_markers_fail_without_writing(self):
        original = "no generated sections\n"
        self.readme.write_text(original, encoding="utf-8")
        result, output = self.run_main()
        self.assertEqual(result, 1)
        self.assertIn("missing", output)
        self.assertEqual(self.readme.read_text(encoding="utf-8"), original)
