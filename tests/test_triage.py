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
        with mock.patch.object(triage, "robots_allows", return_value=robots), mock.patch.object(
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
                self.assertEqual(result["probed_date"], "")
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
        self.assertEqual([call.args[0] for call in probe.call_args_list], ["old-error.example", "new.example"])
