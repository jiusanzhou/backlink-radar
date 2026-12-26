import datetime
import io
import sys
from contextlib import redirect_stdout
from unittest import mock

from helpers import OfflineTestCase, candidate_row
import triage
from validate import CAND_COLUMNS


class TriageTests(OfflineTestCase):
    def test_relative_links_and_html_entities_are_resolved(self):
        base = "https://example.com/directory/page"
        cases = {
            "/submit": "https://example.com/submit",
            "submit-tool": "https://example.com/directory/submit-tool",
            "./submit": "https://example.com/directory/submit",
            "../submit": "https://example.com/submit",
            "//example.com/submit": "https://example.com/submit",
            "submit?a=1&amp;b=2": "https://example.com/directory/submit?a=1&b=2",
        }
        for href, expected in cases.items():
            with self.subTest(href=href):
                html = f'<a href="{href}">Submit your site</a>'
                self.assertEqual(triage.find_submit_link(html, base), expected)

    def test_external_and_non_http_links_are_ignored(self):
        html = """
        <a href="https://other.example/submit">Submit</a>
        <a href="mailto:submit@example.com">Submit</a>
        <a href="javascript:submit()">Submit</a>
        <a href="tel:submit">Submit</a>
        """
        self.assertEqual(triage.find_submit_link(html, "https://example.com/"), "")
        self.assertEqual(
            triage.find_submit_link('<a href="http://[::1/submit">Submit</a>', "https://example.com/"),
            "",
        )

    def test_title_and_ai_signal_decode_entities(self):
        html = '<title>AI &amp; Tools</title><meta name="description" content="LLM &amp; agents">'
        self.assertEqual(triage.extract_title(html), "AI & Tools")
        self.assertEqual(triage.ai_signal("AI &amp; Tools", html), "yes")

    def run_probe(self, responses, robots=True):
        rules = mock.Mock()
        rules.can_fetch.return_value = robots
        with mock.patch.object(triage, "robots_rules", return_value=rules), mock.patch.object(
            triage, "fetch", side_effect=responses
        ):
            return triage.probe("example.com")

    def test_successful_probe_has_date_and_ai_signal(self):
        result = self.run_probe([
            (200, '<title>AI tools</title><a href="/submit">Submit</a>'),
            (200, ""),
        ])
        self.assertEqual(result["probe_status"], "ok")
        self.assertEqual(result["probe_http"], "200")
        self.assertEqual(result["ai_signal"], "yes")
        self.assertEqual(result["submit_probe"], "https://example.com/submit")
        self.assertTrue(result["probed_date"])

    def test_redirect_empty_and_server_errors_are_retryable(self):
        for response in ((308, ""), (200, "   "), (500, "server error"), (0, "")):
            with self.subTest(response=response):
                result = self.run_probe([response])
                self.assertEqual(result["probe_status"], "error")
                self.assertTrue(result["probed_date"])
                self.assertEqual(result["ai_signal"], "")

    def test_blocked_and_dead_are_terminal_probe_results(self):
        blocked = self.run_probe([], robots=False)
        self.assertEqual(blocked["probe_status"], "blocked")
        self.assertTrue(blocked["probed_date"])

        forbidden = self.run_probe([(403, "")])
        self.assertEqual(forbidden["probe_status"], "blocked")
        self.assertTrue(forbidden["probed_date"])

        dead = self.run_probe([(404, "")])
        self.assertEqual(dead["probe_status"], "dead")
        self.assertTrue(dead["probed_date"])

    def test_submit_page_signals_use_the_existing_response(self):
        with mock.patch.object(triage, "fetch", side_effect=[
            (200, '<title>AI Tools Directory</title><a href="/submit">Submit</a>'),
            (200, '''<html lang="zh-CN"><head><title>Submit to the directory</title>
                <style>paid submission</style></head><body>Free submission with a featured listing.
                Verify your email. No registration required.
                <form><input type="email"><textarea></textarea></form></body></html>'''),
        ]) as fetch:
            rules = mock.Mock()
            rules.can_fetch.return_value = True
            with mock.patch.object(triage, "robots_rules", return_value=rules):
                result = triage.probe("example.com")
        self.assertEqual(fetch.call_count, 2)
        self.assertEqual(result["submit_http"], "200")
        self.assertEqual(result["submit_lang"], "zh-cn")
        self.assertEqual(result["submit_form"], "yes")
        self.assertEqual(result["probe_category"], "directory")
        self.assertEqual(result["probe_fee"], "free_upsell")
        self.assertEqual(result["probe_login"], "email")
        self.assertEqual(rules.can_fetch.call_args_list, [mock.call(triage.UA, "/"), mock.call(triage.UA, "/submit")])

    def test_page_signals_are_conservative_and_ignore_script_text(self):
        signals = triage.page_signals("<script>paid submission</script><p>Independent notes</p>")
        self.assertEqual(signals["probe_fee"], "")
        self.assertEqual(signals["probe_login"], "")
        self.assertEqual(signals["probe_category"], "")
        self.assertEqual(signals["submit_form"], "no")
        paid = triage.page_signals("Free submission available; paid submission required after review.")
        self.assertEqual(paid["probe_fee"], "paid")

    def test_submit_entry_network_errors_are_retryable(self):
        result = self.run_probe([
            (200, '<title>Directory</title><a href="/submit">Submit</a>'),
            (500, "temporary"),
        ])
        self.assertEqual(result["probe_status"], "error")
        self.assertEqual(result["submit_http"], "500")
        self.assertEqual(result["submit_probe"], "")

    def test_atomic_save_preserves_original_when_writing_fails(self):
        path = self.path("candidates.csv")
        original = b"host,source\nexample.com,issue\n"
        path.write_bytes(original)
        with mock.patch.object(triage, "CANDIDATES", path), mock.patch(
            "csv.DictWriter.writerows", side_effect=OSError("simulated disk failure")
        ):
            with self.assertRaises(OSError):
                triage.save_rows([{"host": "new.example", "source": "issue"}], ["host", "source"])
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual(list(self.tmp.glob("*.tmp")), [])

    def test_atomic_save_uses_lf_line_endings(self):
        path = self.path("candidates.csv")
        path.write_bytes(b"host,source\r\nold.example,issue\r\n")
        with mock.patch.object(triage, "CANDIDATES", path):
            triage.save_rows([{"host": "new.example", "source": "issue"}], ["host", "source"])
        data = path.read_bytes()
        self.assertNotIn(b"\r\n", data)
        self.assertEqual(data, b"host,source\nnew.example,issue\n")

    def test_backfill_only_uses_saved_titles_without_network_or_guessing(self):
        path = self.write_csv(self.path("candidates.csv"), CAND_COLUMNS, [
            candidate_row(host="directory.example", probe_status="ok", probed_date="2026-12-24", probe_title="General Web Directory"),
            candidate_row(host="entry.example", probe_status="ok", probed_date="2026-12-24", submit_title="A product launch platform"),
            candidate_row(host="explicit.example", probe_title="Web Directory", probe_category="profile"),
            candidate_row(host="unknown.example", probe_title="Independent notes for makers"),
        ])
        with mock.patch.object(triage, "CANDIDATES", path), mock.patch.object(
            triage, "probe"
        ) as probe, mock.patch.object(
            sys, "argv", ["triage.py", "--backfill-only"]
        ), redirect_stdout(io.StringIO()) as output:
            self.assertEqual(triage.main(), 0)
        probe.assert_not_called()
        rows = {row["host"]: row for row in self.read_csv(path)}
        self.assertEqual(rows["directory.example"]["probe_category"], "directory")
        self.assertEqual(rows["entry.example"]["probe_category"], "launch")
        self.assertEqual(rows["explicit.example"]["probe_category"], "profile")
        self.assertEqual(rows["unknown.example"]["probe_category"], "")
        self.assertEqual(rows["directory.example"]["probed_date"], "2026-12-24")
        self.assertIn("2 categories inferred", output.getvalue())
        self.assertIn("no network requests", output.getvalue())

    def test_retry_errors_selects_old_errors_and_unprobed_rows_only(self):
        path = self.write_csv(self.path("candidates.csv"), CAND_COLUMNS, [
            candidate_row(host="old-error.example", probe_status="error", probe_http="0", probed_date="2026-12-24"),
            candidate_row(host="done.example", probe_status="ok", probe_http="200", probed_date="2026-12-24"),
            candidate_row(host="new.example"),
        ])
        result = {
            "probe_status": "error", "probe_http": "0", "probe_title": "",
            "ai_signal": "", "submit_probe": "", "probed_date": "",
        }
        with mock.patch.object(triage, "CANDIDATES", path), mock.patch.object(
            triage, "probe", return_value=result
        ) as probe, mock.patch.object(sys, "argv", ["triage.py", "--retry-errors"]), redirect_stdout(io.StringIO()):
            self.assertEqual(triage.main(), 0)
        self.assertEqual([call.args[0] for call in probe.call_args_list], ["new.example", "old-error.example"])

    def test_refresh_all_includes_dated_rows_and_excludes_skipped(self):
        path = self.write_csv(self.path("candidates.csv"), CAND_COLUMNS, [
            candidate_row(host="done.example", probe_status="ok", probe_http="200", probed_date="2026-12-24"),
            candidate_row(host="failure.example", probe_status="error", probe_http="0", probed_date="2026-12-23"),
            candidate_row(host="new.example"),
            candidate_row(host="skipped.example", status="skipped"),
        ])
        result = {"probe_status": "ok", "probe_http": "200", "probe_title": "", "ai_signal": "no", "submit_probe": "", "probed_date": datetime.date.today().isoformat()}
        with mock.patch.object(triage, "CANDIDATES", path), mock.patch.object(
            triage, "probe", return_value=result
        ) as probe, mock.patch.object(triage.time, "sleep"), mock.patch.object(
            sys, "argv", ["triage.py", "--refresh-all"]
        ), redirect_stdout(io.StringIO()):
            self.assertEqual(triage.main(), 0)
        self.assertEqual([call.args[0] for call in probe.call_args_list], ["new.example", "failure.example", "done.example"])

    def test_resume_refresh_skips_todays_successes_and_retries_errors(self):
        today = datetime.date.today().isoformat()
        path = self.write_csv(self.path("candidates.csv"), CAND_COLUMNS, [
            candidate_row(host="done.example", probe_status="ok", probe_http="200", probed_date=today),
            candidate_row(host="blocked.example", probe_status="blocked", probe_http="403", probed_date=today),
            candidate_row(host="retry.example", probe_status="error", probe_http="0", probed_date=today),
            candidate_row(host="old.example", probe_status="ok", probe_http="200", probed_date="2026-12-24"),
            candidate_row(host="new.example"),
            candidate_row(host="skipped.example", status="skipped", probe_status="error", probed_date=today),
        ])
        result = {"probe_status": "ok", "probe_http": "200", "probe_title": "", "ai_signal": "no", "submit_probe": "", "probed_date": today}
        with mock.patch.object(triage, "CANDIDATES", path), mock.patch.object(
            triage, "probe", return_value=result
        ) as probe, mock.patch.object(
            sys, "argv", ["triage.py", "--refresh-all", "--resume-refresh"]
        ), redirect_stdout(io.StringIO()):
            self.assertEqual(triage.main(), 0)
        self.assertEqual([call.args[0] for call in probe.call_args_list], ["new.example", "old.example", "retry.example"])

    def test_resume_refresh_aggregates_the_complete_checkpoint(self):
        today = datetime.date.today().isoformat()
        path = self.write_csv(self.path("candidates.csv"), CAND_COLUMNS, [
            candidate_row(host=f"done-{index}.example", probe_status="ok", probe_http="200", probed_date=today)
            for index in range(3)
        ] + [candidate_row(host="old.example", probe_status="ok", probe_http="200", probed_date="2026-12-24")])
        result = {"probe_status": "error", "probe_http": "0", "probe_title": "", "ai_signal": "", "submit_probe": "", "probed_date": today}
        with mock.patch.object(triage, "CANDIDATES", path), mock.patch.object(
            triage, "probe", return_value=result
        ), mock.patch.object(
            sys, "argv", ["triage.py", "--refresh-all", "--resume-refresh"]
        ), redirect_stdout(io.StringIO()) as output:
            self.assertEqual(triage.main(), 0)
        self.assertIn("refresh coverage: 4/4", output.getvalue())
        self.assertIn("done: 1 probed, 0 remaining, errors=1 (25.0%)", output.getvalue())

    def test_resume_refresh_rejects_widespread_failure_across_checkpoint(self):
        today = datetime.date.today().isoformat()
        path = self.write_csv(self.path("candidates.csv"), CAND_COLUMNS, [
            candidate_row(host=f"done-{index}.example", probe_status="ok", probe_http="200", probed_date=today)
            for index in range(3)
        ] + [candidate_row(host="old.example", probe_status="ok", probe_http="200", probed_date="2026-12-24")])
        result = {"probe_status": "error", "probe_http": "0", "probe_title": "", "ai_signal": "", "submit_probe": "", "probed_date": today}
        with mock.patch.object(triage, "CANDIDATES", path), mock.patch.object(
            triage, "probe", return_value=result
        ), mock.patch.object(
            sys, "argv", ["triage.py", "--refresh-all", "--resume-refresh", "--max-error-rate", "0.2"]
        ), redirect_stdout(io.StringIO()):
            self.assertEqual(triage.main(), 2)

    def test_refresh_time_budget_saves_completed_and_reports_remaining(self):
        path = self.write_csv(self.path("candidates.csv"), CAND_COLUMNS, [
            candidate_row(host="a.example"), candidate_row(host="b.example"),
        ])
        result = {"probe_status": "ok", "probe_http": "200", "probe_title": "", "ai_signal": "no", "submit_probe": "", "probed_date": datetime.date.today().isoformat()}
        with mock.patch.object(triage, "CANDIDATES", path), mock.patch.object(
            triage, "probe", return_value=result
        ), mock.patch.object(triage.time, "monotonic", side_effect=[0, 100]), mock.patch.object(
            triage.time, "sleep"
        ), mock.patch.object(sys, "argv", ["triage.py", "--refresh-all", "--max-seconds", "1"]), redirect_stdout(io.StringIO()) as output:
            self.assertEqual(triage.main(), 3)
        self.assertIn("1 remaining", output.getvalue())
        self.assertIn("do not publish", output.getvalue())

    def test_full_refresh_rejects_widespread_network_failure(self):
        path = self.write_csv(self.path("candidates.csv"), CAND_COLUMNS, [candidate_row(host="a.example")])
        result = {"probe_status": "error", "probe_http": "0", "probe_title": "", "ai_signal": "", "submit_probe": "", "probed_date": datetime.date.today().isoformat()}
        with mock.patch.object(triage, "CANDIDATES", path), mock.patch.object(
            triage, "probe", return_value=result
        ), mock.patch.object(sys, "argv", ["triage.py", "--refresh-all", "--max-error-rate", "0.1"]), redirect_stdout(io.StringIO()):
            self.assertEqual(triage.main(), 2)
