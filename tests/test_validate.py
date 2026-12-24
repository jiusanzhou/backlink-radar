from helpers import OfflineTestCase, backlink_row, candidate_row
import validate
from radar_utils import valid_url


class ValidationTests(OfflineTestCase):
    def files(self, backlinks=None, candidates=None):
        bl = self.write_csv(
            self.path("backlinks.csv"), validate.BL_COLUMNS,
            backlinks if backlinks is not None else [backlink_row()],
        )
        cand = self.write_csv(
            self.path("candidates.csv"), validate.CAND_COLUMNS,
            candidates if candidates is not None else [candidate_row()],
        )
        return bl, cand

    def test_valid_files_and_retryable_error_shape_pass(self):
        bl, cand = self.files(candidates=[
            candidate_row(host="blocked.example", probe_status="blocked", probed_date="2026-12-24"),
            candidate_row(host="retry.example", probe_status="error", probe_http="0"),
        ])
        self.assertEqual(validate.validate_files(bl, cand), [])

    def test_short_candidate_row_reports_missing_columns_not_exception(self):
        row = candidate_row()
        short = [row[column] for column in validate.CAND_COLUMNS[:9]]
        bl, cand = self.files(candidates=[short])
        errors = validate.validate_files(bl, cand)
        self.assertTrue(any("missing field(s)" in error for error in errors))
        self.assertTrue(any("probe_status" in error for error in errors))

    def test_extra_fields_are_reported(self):
        row = candidate_row()
        values = [row[column] for column in validate.CAND_COLUMNS] + ["unexpected"]
        bl, cand = self.files(candidates=[values])
        errors = validate.validate_files(bl, cand)
        self.assertTrue(any("extra field(s)" in error for error in errors))

    def test_bad_urls_dates_and_probe_http_are_rejected(self):
        bl, cand = self.files(
            backlinks=[backlink_row(evidence_url="https://", verified_date="not-a-date")],
            candidates=[candidate_row(
                suggested_submit_url="https://",
                submit_probe="https://bad url.example/submit",
                probe_status="ok",
                probe_http="zero",
                probed_date="2026-02-30",
            )],
        )
        errors = validate.validate_files(bl, cand)
        joined = "\n".join(errors)
        self.assertIn("evidence_url invalid", joined)
        self.assertIn("verified_date", joined)
        self.assertIn("suggested_submit_url invalid", joined)
        self.assertIn("submit_probe invalid", joined)
        self.assertIn("probe_http", joined)
        self.assertIn("probed_date", joined)

    def test_probe_status_and_date_must_agree_except_retryable_errors(self):
        bl, cand = self.files(candidates=[
            candidate_row(host="ok-no-date.example", probe_status="ok", probe_http="200"),
            candidate_row(host="date-no-status.example", probed_date="2026-12-24"),
            candidate_row(host="bad-zero.example", probe_status="ok", probe_http="0", probed_date="2026-12-24"),
        ])
        errors = validate.validate_files(bl, cand)
        self.assertEqual(len(errors), 3)

    def test_live_rel_dead_notes_target_and_score_are_required(self):
        bl, cand = self.files(backlinks=[
            backlink_row(host="live.example", rel="", score="", target_site=""),
            backlink_row(host="dead.example", status="dead", rel="", evidence_url="", notes="", score="1"),
        ])
        errors = validate.validate_files(bl, cand)
        joined = "\n".join(errors)
        self.assertIn("score is required", joined)
        self.assertIn("target_site is required", joined)
        self.assertIn("status=live requires measured rel", joined)
        self.assertIn("status=dead requires notes", joined)

    def test_duplicate_and_cross_file_hosts_are_reported(self):
        bl, cand = self.files(
            backlinks=[backlink_row(), backlink_row()],
            candidates=[candidate_row(host="www.example.com")],
        )
        errors = validate.validate_files(bl, cand)
        self.assertTrue(any("duplicate host" in error for error in errors))
        self.assertTrue(any("cross-file" in error for error in errors))

    def test_wrong_header_stops_row_parsing_safely(self):
        bl, cand = self.files()
        cand.write_text("host,source\nexample.com,issue\n", encoding="utf-8")
        errors = validate.validate_files(bl, cand)
        self.assertTrue(any("columns mismatch" in error for error in errors))

    def test_url_parser_requires_http_scheme_and_hostname(self):
        for url in ("https://", "ftp://example.com/file", "https://bad url.example", "example.com"):
            self.assertFalse(valid_url(url), url)
        self.assertTrue(valid_url("https://example.com/submit?x=1"))
        self.assertFalse(validate.valid_date(None))
