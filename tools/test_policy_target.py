from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

import monorepo_audit as writer
import policy_target


class PolicyTarget(TestCase):
    def test_explicit_single_destination(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "target.txt"
            for mode in ("monorepo", "legacy"):
                for end in ("", "\n", "\r\n"):
                    path.write_bytes((mode + end).encode())
                    self.assertEqual(policy_target.read(path), mode)

    def test_no_default_or_ambiguous_destination(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "target.txt"
            with self.assertRaises(ValueError):
                policy_target.read(path)
            for data in (b"", b"Legacy", b"monorepo ", b"legacy\nmonorepo", b"legacy\n\n", b"other"):
                path.write_bytes(data)
                with self.assertRaises(ValueError):
                    policy_target.read(path)

    def test_preview_stays_read_only_with_pending_changes(self):
        head = "a"*64
        plan = dict(base=head, files={}, edition="第7版", sha="b"*40,
                    skill="c"*40, quality="d"*40, branch="automation/adopt-x")
        with mock.patch.object(writer.adoption, "checkout", return_value=(head, {})), \
             mock.patch.object(writer.adoption, "reconcile", return_value=plan), \
             mock.patch.object(writer.audit, "api", side_effect=[{"sha": head}, []]*2) as api, \
             mock.patch.object(writer.cycle, "weekly", return_value=""), \
             mock.patch.object(writer.audit, "publish") as publish, mock.patch("builtins.print"), \
             mock.patch("sys.argv", ["monorepo_audit", "downstream"]):
            self.assertEqual(writer.main(), 0)
            plan["files"]["AGENTS.md"] = "pending"
            self.assertEqual(writer.main(), 1)
            self.assertTrue(all("change" not in c.kwargs for c in api.call_args_list))
            publish.assert_not_called()

    def test_pull_request_cannot_publish_even_with_selected_target(self):
        env = dict(IMMUTIVE_POLICY_TARGET="monorepo", GITHUB_REPOSITORY="Immutive/.github",
                   GITHUB_REF="refs/heads/main", GITHUB_EVENT_NAME="pull_request")
        with mock.patch.dict("os.environ", env, clear=True), \
             mock.patch("sys.argv", ["monorepo_audit", "downstream", "--publish"]), \
             mock.patch.object(writer.audit, "publish") as publish:
            with self.assertRaisesRegex(ValueError, "active policy branch"):
                writer.main()
            publish.assert_not_called()

    def test_only_selected_destination_can_submit(self):
        import submit
        for active, inactive in (("legacy", "Immutive"), ("monorepo", "StructuralView"),
                                 ("monorepo", "ValueCollections"), ("monorepo", "Other")):
            with mock.patch.object(policy_target, "read", return_value=active), mock.patch.object(submit, "gh") as gh:
                with self.assertRaisesRegex(ValueError, "反映先"):
                    submit.submit(inactive, {})
                gh.assert_not_called()

    def test_no_second_update_during_review(self):
        import monorepo as m
        head = "a"*64
        pending = {"head": {"ref": "automation/adopt-prior", "repo": {"full_name": "Immutive/Immutive"}}}
        for queue in ([pending], [pending]*100):
            with mock.patch.object(m, "checkout", return_value=(head, {})), \
                 mock.patch.object(m, "reconcile", return_value={}), \
                 mock.patch.object(m, "review", return_value={}), \
                 mock.patch.object(m.submit, "gh", side_effect=[{"sha": head}, queue]), \
                 mock.patch.object(m.submit, "submit") as submit:
                with self.assertRaisesRegex(ValueError, "Reconcile"):
                    m.submit_after_switch(None, {})
                submit.assert_not_called()
