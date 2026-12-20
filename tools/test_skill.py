"""スキルは方針の採用判定から独立して照合する。"""
import base64
import subprocess
import unittest
from unittest.mock import patch

import audit

CURRENT = "c" * 40
OLDER = "d" * 40
HEAD = "b" * 64
ROOT = "repos/Immutive/StructuralView/"
BODY = "採用した手順\n"


def link(sha):
    return f"[共通開発手順](https://github.com/Immutive/.github/blob/{sha}/.agents/skills/immutive-development/SKILL.md)"


class SkillTests(unittest.TestCase):
    @patch("audit.api")
    def test_not_pinned_or_duplicate(self, api):
        for record in ("", "<!-- " + link(CURRENT) + " -->", "```\n" + link(CURRENT) + "\n```"):
            self.assertEqual(audit.skill_status(ROOT, HEAD, record), "未採用")
        for record in (link("main"), link(CURRENT).replace("手順", "手順の版"),
                       link(CURRENT) + "\n" + link(CURRENT)):
            self.assertIn("不備", audit.skill_status(ROOT, HEAD, record))
        api.assert_not_called()

    @patch("audit.git")
    @patch("audit.api")
    def test_independent_history_and_exact_copy(self, api, git):
        git.side_effect = lambda root, action, *args: CURRENT + "\n" + OLDER if action == "log" else BODY
        api.return_value = {"content": base64.b64encode(BODY.encode()).decode()}
        for sha, expected in ((CURRENT, "一致"), (OLDER, "旧版")):
            self.assertIn(expected, audit.skill_status(ROOT, HEAD, link(sha)))
            api.assert_called_with(ROOT + "contents/" + audit.SKILL + "?ref=" + HEAD)
        api.return_value = {"content": "YQ=="}
        self.assertIn("差異", audit.skill_status(ROOT, HEAD, link(CURRENT)))
        self.assertIn("不備", audit.skill_status(ROOT, HEAD, link("e" * 40)))

    @patch("audit.skill_status", side_effect=subprocess.CalledProcessError(1, "gh"))
    @patch("audit.status", return_value=("反映済み", True))
    @patch("audit.api")
    def test_skill_failure_keeps_policy_and_fails_audit(self, api, status, skill):
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc)

        def get(path, **kwargs):
            return {"issues": [], "pulls": [], "milestones": [], "commits": {"sha": HEAD},
                    "contents": {"content": "YQ=="}}[path.split("/")[3].split("?")[0]]
        api.side_effect = get
        with patch("builtins.print"):
            report, errors = audit.report(CURRENT, "第3版", now, now)
        self.assertTrue(errors)
        self.assertIn("反映済み", report)
        self.assertIn("手順 未確認", report)

    @patch("audit.subprocess.check_output")
    def test_read_all_pages_without_slurp(self, run):
        run.return_value = '[{"number":1}]\n[{"number":2}]\n'
        self.assertEqual(audit.api("repos/Immutive/StructuralView/issues", pages=True),
                         [{"number": 1}, {"number": 2}])
        args = run.call_args.args[0]
        self.assertIn("--paginate", args)
        self.assertNotIn("--slurp", args)
        run.return_value = "[]\n"
        self.assertEqual(audit.api("test", pages=True), [])
        for invalid in ("", "{}\n", "[]\nnull", "[]\n["):
            run.return_value = invalid
            with self.assertRaises(ValueError):
                audit.api("test", pages=True)
