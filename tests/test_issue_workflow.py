from pathlib import Path

from helpers import OfflineTestCase
import intake


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = (ROOT / ".github" / "workflows" / "issue-intake.yml").read_text(encoding="utf-8")


class IssueWorkflowTests(OfflineTestCase):
    def test_untrusted_issue_body_is_never_interpolated_or_used_as_pr_metadata(self):
        self.assertNotIn("github.event.issue.body", WORKFLOW)
        self.assertNotIn("github.event.issue.title", WORKFLOW)
        self.assertIn('--body "$RUNNER_TEMP/issue.md"', WORKFLOW)
        self.assertIn('git commit -m "Intake $KIND $HOST from issue #$ISSUE_NUMBER"', WORKFLOW)
        self.assertIn('title="Intake candidate $HOST from issue #$ISSUE_NUMBER"', WORKFLOW)

    def test_only_reviewed_events_can_reach_the_write_job(self):
        self.assertIn("needs.prepare.outputs.outcome == 'valid'", WORKFLOW)
        self.assertIn("github.event.label.name == 'ready-to-intake'", WORKFLOW)
        self.assertIn("issues: write", WORKFLOW)
        self.assertIn("contents: write", WORKFLOW)
        self.assertIn("pull-requests: write", WORKFLOW)
        self.assertNotIn("pull_request_target", WORKFLOW)
        self.assertNotIn("secrets:", WORKFLOW)

    def test_publication_has_no_main_push_force_push_or_auto_merge(self):
        self.assertIn('git push origin "HEAD:refs/heads/$BRANCH"', WORKFLOW)
        self.assertNotIn("HEAD:main", WORKFLOW)
        self.assertNotIn("--force", WORKFLOW)
        self.assertNotIn("gh pr merge", WORKFLOW)
        self.assertNotIn("--auto", WORKFLOW)
        self.assertNotIn("auto_merge", WORKFLOW)
        self.assertIn("issue_updated_at", WORKFLOW)
        self.assertIn("body_sha256", WORKFLOW)
        self.assertIn("base_sha", WORKFLOW)
        self.assertEqual(WORKFLOW.count("git ls-remote origin refs/heads/main"), 2)
        self.assertNotIn("git rev-parse origin/main", WORKFLOW)
        self.assertIn("shasum -a 256 -c checksums.txt", WORKFLOW)

    def test_payload_paths_are_exact_and_exclude_submit_flows(self):
        for kind in ("candidate", "measured"):
            for path in intake.ALLOWED_PAYLOAD_PATHS[kind]:
                self.assertNotIn("..", path)
                self.assertFalse(path.startswith("site/public/flows/"))
                self.assertFalse(path.startswith("data/submit-flows/"))
        self.assertNotIn("data/backlinks.csv", intake.ALLOWED_PAYLOAD_PATHS["candidate"])

    def test_issue_forms_use_recognized_labels_and_complete_declarations(self):
        candidate = (ROOT / ".github" / "ISSUE_TEMPLATE" / "new-site.yml").read_text(encoding="utf-8")
        measured = (ROOT / ".github" / "ISSUE_TEMPLATE" / "measured-report.yml").read_text(encoding="utf-8")
        self.assertIn('labels: ["site-suggestion"]', candidate)
        self.assertIn('labels: ["measured-report"]', measured)
        self.assertEqual(candidate.count("required: true"), 7)
        self.assertEqual(measured.count("required: true"), 12)
        self.assertEqual(candidate.count("- label:"), intake.DECLARATION_COUNT)
        self.assertEqual(measured.count("- label:"), intake.DECLARATION_COUNT)
        for title in ("站点域名 / Host", "提交入口 / Submit URL", "站点类型 / Category", "费用 / Fee", "注册门槛 / Login", "声明 / Declaration"):
            self.assertIn(title, candidate)
            self.assertIn(title, measured)
        for title in ("目标站点 / Target site", "实测状态 / Status", "链接属性 / rel", "实测日期 / Verified date", "上线证据 URL / Evidence URL", "AI 相关性 / AI related", "回执与备注 / Receipt and notes"):
            self.assertIn(title, measured)
