import base64
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import audit

SHA = "a" * 40
BASE = "b" * 64
PINS = [(SHA, "第2版")] * 2
BODY = f"""Refs #206 POLICY
Policy {SHA}
AI-Design v0 の保証範囲を維持する。
AI-Implementation 二つの参照と検証の手順を更新した。
AI-Tests 旧版の照合が入らないことをテストした。
Evidence 軽量検査と単体検査の結果を確認した。
Remaining なし"""
PR = dict(body=BODY, merged_at="2026-12-21", state="closed", number=91, merge_commit_sha=BASE)
ISSUES = [dict(number=206, body="Result #91 統合を確認した。")]
CI = dict(head_sha=BASE, head_branch="main", event="push", id=5, status="completed", conclusion="success")


class AdoptionTests(unittest.TestCase):
    def check(self, pr=PR, pins=PINS, issues=ISSUES, runs=(CI,)):
        return audit.status("StructuralView", SHA, "第2版", pins, [pr], issues, runs)[1]

    def test_adopted(self):
        self.assertTrue(self.check())
        self.assertTrue(audit.status("ValueCollections", SHA, "第2版", PINS,
                        [dict(PR, body=BODY.replace("#206 POLICY", "#7"))],
                        [dict(ISSUES[0], number=7)], [CI])[1])

    def test_incomplete_records(self):
        for body in ("", BODY.replace(SHA, BASE), BODY.replace("なし", "#7 に確認事項あり"),
                     BODY.replace("AI-Tests", "Test"), BODY.replace("Evidence", "Evidence TODO"),
                     "```\n" + BODY + "\n```", BODY + "\nRemaining なし"):
            self.assertFalse(self.check(pr=dict(PR, body=body)))
        self.assertFalse(self.check(issues=[dict(ISSUES[0], body="Result #910 不一致")]))
        self.assertFalse(self.check(pins=PINS[:1] + [None]))
        self.assertFalse(self.check(pr=dict(PR, merged_at=None)))
        self.assertFalse(self.check(pr=dict(PR, merged_at=None, state="open")))

    def test_links_only_and_duplicates(self):
        for pulls in ([], [PR, PR]):
            self.assertFalse(audit.status("StructuralView", SHA, "第2版", PINS, pulls, ISSUES, [CI])[1])

    def test_exact_integration_ci(self):
        for runs in ([], [dict(CI, head_sha=SHA)], [dict(CI, event="pull_request")],
                     [dict(CI, head_branch="test")], [CI, dict(CI, id=6, conclusion="failure")],
                     [dict(CI, status="queued", conclusion=None)]):
            self.assertFalse(self.check(runs=runs))

    @patch("audit.api")
    def test_open_pr_is_audited_even_if_issue_list_omits_it(self, api):
        expected = audit.branch(SHA)
        pr = dict(PR, state="open", merged_at=None, body="未記入", base={"ref": "main"},
                  head={"ref": expected, "label": "Immutive:" + expected})
        file = {"content": base64.b64encode(b"missing").decode()}
        for mixed in ([], [dict(pr, pull_request={})]):
            def get(path, **kwargs):
                return {"issues": mixed, "pulls": [pr], "milestones": [],
                        "commits": {"sha": BASE}, "contents": file}[path.split("/")[3].split("?")[0]]
            api.side_effect = get
            _, ok, summary, warnings, _, _, _ = audit.inspect("StructuralView", SHA, "第2版", datetime.now().date())
            self.assertFalse(ok)
            self.assertIn("PR 1", summary)
            self.assertEqual(sum("PR #91" in w for w in warnings), 1)

    @patch("audit.inspect")
    def test_partial_failure_and_delay(self, inspect):
        inspect.side_effect = [ValueError("private"), ("更新 PR が必要", False, "3", ["#13 Next"], ["保留 #18"], "未採用", "旧版")]
        now = datetime.now(timezone.utc)
        with patch("builtins.print"):
            text, error = audit.report(SHA, "第2版", now, now-timedelta(days=7))
        self.assertTrue(error)
        self.assertIn("未確認", text)
        self.assertNotIn("private", text)
        self.assertIn("7日以上", text)
        self.assertIn("保留 #18", text)
        self.assertIn("ValueCollections/issues/13", text)

    @patch("audit.api")
    def test_tracker_preserves_notes_and_reopens(self, api):
        def issue(message, state):
            return dict(body=f"before\n{audit.BEGIN}\n{message}\n{audit.END}\nafter", state=state)
        old = issue("old", "closed")
        new = issue("new", "open")
        api.side_effect = [old, old, new]
        audit.publish("new")
        api.assert_called_with(audit.TRACKER, change=new)
        api.side_effect = [new]
        audit.publish("new")

    @patch("audit.api")
    def test_refuse_to_overwrite(self, api):
        api.side_effect = [{"body": audit.BEGIN + audit.END, "state": "open"}, {"body": "edited"}]
        with self.assertRaises(RuntimeError):
            audit.publish("data")
        api.side_effect = [{"body": audit.BEGIN * 2 + audit.END}]
        with self.assertRaises(ValueError):
            audit.publish("data")
        self.assertTrue(all(not c.kwargs for c in api.call_args_list))
