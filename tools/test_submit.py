import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import submit


SV, VC = "StructuralView", "ValueCollections"
PLAN = dict(quality="1" * 40, sha="a" * 40, base="b" * 40, branch="automation/policy-" + "a" * 12, edition="第2版",
            files={"AGENTS.md": "規約", ".github/pull_request_template.md": "共通の確認項目"})
REVIEW = dict(quality=PLAN["quality"], sha=PLAN["sha"], base=PLAN["base"], design="既存の版別方針を維持します。",
              implementation="テンプレートの参照先を更新します。",
              tests="固定リンクと採用版の整合性を確認します。",
              evidence="二つの文書で同じコミットを確認しました。", remaining="なし")
MAIN = {"sha": PLAN["base"], "commit": {"tree": {"sha": "c" * 40}}}
USER = {"login": "P-tan", "id": 123}
TREE, COMMIT = {"sha": "d" * 40}, {"sha": "e" * 40}


class SubmitTest(unittest.TestCase):
    def setUp(self):
        # These tests explicitly exercise the legacy route used during a rollback.
        route = patch("submit.policy_target.read", return_value="legacy")
        route.start()
        self.addCleanup(route.stop)

    @patch("submit.Path.read_text", return_value=json.dumps(REVIEW))
    @patch("submit.subprocess.check_output", return_value=json.dumps(PLAN).encode())
    def test_default_json_without_gh(self, run, read):
        output = io.StringIO()
        with redirect_stdout(output):
            submit.main(["/tmp/checkout", SV, "review.json"])
        run.assert_called_once()
        args = run.call_args.args[0]
        self.assertTrue(args[1].endswith("propose.py"))
        self.assertEqual(args[2:], ["/tmp/checkout", SV])
        plan = json.loads(output.getvalue())
        self.assertEqual({key: plan[key] for key in PLAN}, PLAN)
        self.assertEqual(plan["title"], "共通開発方針 第2版を反映する")
        self.assertFalse(plan["draft"])
        self.assertEqual(plan["body"].splitlines()[:7], [
            "Refs #206 POLICY", "Policy " + PLAN["sha"], "AI-Design " + REVIEW["design"],
            "AI-Implementation " + REVIEW["implementation"], "AI-Tests " + REVIEW["tests"],
            "Evidence " + REVIEW["evidence"], "Remaining なし"])
        self.assertIn("https://github.com/Immutive/.github/issues/1", plan["body"])

    def test_product_base_can_be_sha256_but_must_match_the_review(self):
        plan = dict(PLAN, base="b" * 64)
        review = dict(REVIEW, base=plan["base"])
        self.assertEqual(submit.prepare(SV, plan, review)["base"], plan["base"])
        with self.assertRaises(ValueError):
            submit.prepare(SV, plan, REVIEW)
        with self.assertRaises(ValueError):
            submit.prepare(SV, dict(plan, sha="a" * 64), dict(review, sha="a" * 64))

    def test_reject_unreviewed_or_malformed_plan(self):
        for key in ("sha", "base", "quality"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                submit.prepare(SV, PLAN, dict(REVIEW, **{key: "f" * 40}))
        for change in [dict(branch="main"), dict(files={}), dict(files={"AGENTS.md": ""}),
                       dict(files={**PLAN["files"], ".github/workflows/check.yml": "run"})]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                submit.prepare(SV, {**PLAN, **change}, REVIEW)
        with self.assertRaises(ValueError):
            submit.prepare("Other", PLAN, REVIEW)

    def test_reject_missing_short_placeholder_and_multiline_assessment(self):
        for key in submit.FIELDS:
            for text in [None, "", "only non-Japanese text", "ここに確認結果を記入してください",
                         "テストは以下の予定です TODO", "影響先を確認しました。\nRemaining なし"]:
                with self.subTest(key=key, text=text), self.assertRaises(ValueError):
                    submit.prepare(SV, PLAN, dict(REVIEW, **{key: text}))
        with self.assertRaises(ValueError):
            submit.prepare(SV, PLAN, dict(REVIEW, evidence="成功"))

    @patch("submit.Path.read_text", return_value=json.dumps(dict(REVIEW, remaining="実機検証")))
    @patch("submit.subprocess.check_output")
    def test_explicit_apply_creates_draft_on_new_branch(self, run, read):
        run.side_effect = [json.dumps(r).encode() for r in (
            PLAN, MAIN, [], [], USER, TREE, COMMIT, {"object": {"sha": PLAN["base"]}},
            {"object": {"sha": PLAN["sha"]}}, {}, {"html_url": "url"})]
        output = io.StringIO()
        with redirect_stdout(output), patch("submit.policy_head", return_value=PLAN["sha"]):
            submit.main(["/tmp/checkout", VC, "review.json", "--apply"])
        self.assertEqual(json.loads(output.getvalue())["url"], "url")
        posts = [(args[0][4], json.loads(kw["input"])) for args, kw in run.call_args_list
                 if kw.get("input")]
        self.assertEqual([path for path, _ in posts], [
            "repos/Immutive/ValueCollections/" + path for path in
            ("git/trees", "git/commits", "git/refs", "pulls")])
        tree, commit, ref, pr = [data for _, data in posts]
        self.assertEqual(tree["base_tree"], MAIN["commit"]["tree"]["sha"])
        self.assertEqual({f["path"]: f["content"] for f in tree["tree"]}, PLAN["files"])
        self.assertEqual(commit["parents"], [PLAN["base"]])
        self.assertEqual(commit["tree"], TREE["sha"])
        self.assertEqual(commit["committer"], commit["author"])
        self.assertEqual(commit["author"]["email"], "123+P-tan@users.noreply.github.com")
        self.assertEqual(ref, {"ref": "refs/heads/" + PLAN["branch"], "sha": COMMIT["sha"]})
        self.assertEqual((pr["head"], pr["base"]), (PLAN["branch"], "main"))
        self.assertTrue(pr["draft"])
        self.assertTrue(pr["body"].startswith("Refs #7\n"))

    def test_preflight_conflicts_stop_before_writes(self):
        for replies in [[dict(MAIN, sha="f" * 40)], [MAIN, [{"number": 7}]],
                        [MAIN, [], [{"ref": PLAN["branch"]}]], [MAIN, [], [], {"login": "other"}]]:
            with self.subTest(replies=replies), patch("submit.gh", side_effect=replies) as gh:
                with self.assertRaises(ValueError):
                    submit.submit(VC, submit.prepare(VC, PLAN, REVIEW))
                self.assertTrue(all(len(c.args) == 1 for c in gh.call_args_list))

    def test_stale_policy_stops_before_creating_branch(self):
        replies = [MAIN, [], [], USER, TREE, COMMIT, {"object": {"sha": PLAN["base"]}},
                   {"object": {"sha": "f" * 40}}]
        with patch("submit.gh", side_effect=replies) as gh, patch("submit.policy_head", return_value=PLAN["sha"]):
            with self.assertRaisesRegex(ValueError, "方針"):
                submit.submit(SV, submit.prepare(SV, PLAN, REVIEW))
            self.assertTrue(gh.call_args.args[0].endswith(".github/git/ref/heads/main"))

    def test_concurrent_main_change_stops_before_ref(self):
        replies = [MAIN, [], [], USER, TREE, COMMIT, {"object": {"sha": "f" * 40}}]
        with patch("submit.gh", side_effect=replies) as gh:
            with self.assertRaisesRegex(ValueError, "main"):
                submit.submit(SV, submit.prepare(SV, PLAN, REVIEW))
            self.assertTrue(gh.call_args.args[0].endswith("git/ref/heads/main"))


if __name__ == "__main__":
    unittest.main()
