import json

from helpers import OfflineTestCase
from validate import validate_submit_flows


def flow():
    return {
        "host": "example.com",
        "measured_on": "2026-12-24",
        "entry": "https://example.com/submit",
        "form": [{"field": "website", "type": "text", "required": True, "fill": "{{target.host}}"}],
        "captcha": {"type": "none"},
        "verification": {"email_required": False, "account_required": False},
        "success": {"text_contains": "done"},
        "evidence_pattern": "https://example.com/{{target.host}}/",
    }


class SubmitFlowValidationTests(OfflineTestCase):
    def test_valid_flow_passes(self):
        directory = self.path("flows")
        directory.mkdir()
        (directory / "example.com.json").write_text(json.dumps(flow()), encoding="utf-8")
        self.assertEqual(validate_submit_flows(directory), [])

    def test_unknown_placeholder_and_non_boolean_flags_fail(self):
        directory = self.path("flows")
        directory.mkdir()
        bad = flow()
        bad["form"][0]["fill"] = "{{target.password}}"
        bad["verification"]["email_required"] = "no"
        (directory / "example.com.json").write_text(json.dumps(bad), encoding="utf-8")
        errors = validate_submit_flows(directory)
        self.assertTrue(any("unsupported placeholder" in error for error in errors))
        self.assertTrue(any("email_required" in error for error in errors))

    def test_host_must_match_filename(self):
        directory = self.path("flows")
        directory.mkdir()
        (directory / "other.example.json").write_text(json.dumps(flow()), encoding="utf-8")
        self.assertTrue(any("must match" in error for error in validate_submit_flows(directory)))
