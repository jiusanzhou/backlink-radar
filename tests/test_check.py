import io
from contextlib import redirect_stdout
from unittest import mock

from helpers import NetworkAccessError, OfflineTestCase, backlink_row
import check
from validate import BL_COLUMNS


class CheckTests(OfflineTestCase):
    def test_network_guard_cannot_be_swallowed_by_fetch(self):
        with self.assertRaises(NetworkAccessError):
            check.fetch("https://example.com/")

    def test_exact_hostname_and_rel_tokens(self):
        html = '<a href="https://WWW.WUMA.DEV./profile" rel="noopener NOFOLLOW">site</a>'
        self.assertEqual(check.rel_of(html, "wuma.dev"), "nofollow")
        self.assertEqual(check.rel_of('<a href="https://wuma.dev" rel="nofollowed">x</a>', "wuma.dev"), "dofollow")
        self.assertEqual(check.rel_of('<a href=https://wuma.dev rel=nofollow>x</a>', "https://wuma.dev"), "nofollow")

    def test_lookalike_hosts_paths_queries_and_userinfo_do_not_match(self):
        hrefs = [
            "https://notwuma.dev/",
            "https://wuma.dev.evil.example/",
            "https://example.com/wuma.dev",
            "https://example.com/?next=wuma.dev",
            "https://wuma.dev@evil.example/",
        ]
        for href in hrefs:
            with self.subTest(href=href):
                self.assertIsNone(check.rel_of(f'<a href="{href}">x</a>', "wuma.dev"))

    def test_relative_protocol_relative_and_entity_links(self):
        self.assertEqual(
            check.rel_of('<a href="/profile">x</a>', "wuma.dev", "https://wuma.dev/evidence"),
            "dofollow",
        )
        self.assertEqual(check.rel_of('<a href="//wuma.dev/a?x=1&amp;y=2">x</a>', "wuma.dev"), "dofollow")
        self.assertIsNone(check.rel_of('<a href="wuma.dev">x</a>', "wuma.dev"))
        self.assertIsNone(check.rel_of('<a href="http://[::1/submit">x</a>', "wuma.dev"))

    def run_main(self, rows, responses):
        path = self.write_csv(self.path("backlinks.csv"), BL_COLUMNS, rows)
        output = io.StringIO()
        with mock.patch.object(check, "BACKLINKS", path), mock.patch.object(
            check, "fetch", side_effect=responses
        ), redirect_stdout(output):
            result = check.main()
        return result, output.getvalue()

    def test_live_ok_and_rel_drift(self):
        row = backlink_row()
        result, output = self.run_main(
            [row], [(200, '<a href="https://wuma.dev" rel="noopener">wuma</a>')]
        )
        self.assertEqual(result, 0, output)
        self.assertIn("OK", output)

        result, output = self.run_main(
            [row], [(200, '<a href="https://wuma.dev" rel="nofollow">wuma</a>')]
        )
        self.assertEqual(result, 1)
        self.assertIn("rel drift", output)

    def test_live_missing_target_and_failed_evidence_are_reported(self):
        result, output = self.run_main([backlink_row(target_site="")], [])
        self.assertEqual(result, 1)
        self.assertIn("no target_site", output)

        result, output = self.run_main([backlink_row()], [(404, "")])
        self.assertEqual(result, 1)
        self.assertIn("HTTP 404", output)

    def test_submitted_and_dead_rows_follow_existing_read_only_behavior(self):
        submitted = backlink_row(status="submitted", rel="", evidence_url="", score="65")
        dead = backlink_row(host="dead.example", status="dead", rel="", evidence_url="")
        result, output = self.run_main([submitted, dead], [(200, "")])
        self.assertEqual(result, 0, output)
        self.assertIn("entry point alive", output)
        self.assertIn("SKIP dead.example", output)
