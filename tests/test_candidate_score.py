from helpers import OfflineTestCase, candidate_row
from candidate_score import CANDIDATE_MAX_SCORE, assess_candidate, infer_category


class CandidateScoreTests(OfflineTestCase):
    def test_full_candidate_score_is_independent_of_live_and_rel(self):
        row = candidate_row(
            probe_status="ok", submit_probe="https://candidate.example/submit",
            probe_category="launch", probe_fee="free", probe_login="none", ai_signal="yes",
        )
        first = assess_candidate(row)
        second = assess_candidate({**row, "status": "live", "rel": "dofollow"})
        self.assertEqual(first, second)
        self.assertEqual(first["submission_priority"], {"score": 65, "observed": 5, "total": 5})
        self.assertEqual(CANDIDATE_MAX_SCORE, 65)

    def test_observed_zero_values_count_toward_coverage(self):
        result = assess_candidate(candidate_row(
            submit_probe="https://candidate.example/submit", probe_category="directory",
            probe_fee="paid", probe_login="account", ai_signal="no",
        ))["submission_priority"]
        self.assertEqual(result, {"score": 30, "observed": 5, "total": 5})

    def test_unknown_dimensions_are_not_observed(self):
        result = assess_candidate(candidate_row(submit_probe="https://candidate.example/submit"))
        self.assertEqual(result["submission_priority"], {"score": 10, "observed": 1, "total": 5})
        self.assertEqual(result["probe_category"], "")
        self.assertEqual(result["probe_fee"], "")
        self.assertEqual(result["probe_login"], "")

    def test_existing_titles_supply_only_explicit_category_hints(self):
        self.assertEqual(infer_category("The AI Tools Directory"), "directory")
        self.assertEqual(infer_category("A product launch platform"), "launch")
        self.assertEqual(infer_category("Independent notes for makers"), "")
        result = assess_candidate(candidate_row(
            probe_title="General Web Directory", submit_probe="https://candidate.example/submit",
            probe_category="profile",
        ))
        self.assertEqual(result["probe_category"], "profile")
        self.assertEqual(result["submission_priority"]["score"], 20)
