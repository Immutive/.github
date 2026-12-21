import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import call, patch

import propose as p


SV, VC = p.REPOS
V2, V3 = "2" * 40, "3" * 40
LINK = f"[Immutive 共通開発方針 第1版]({p.BLOB}{p.FIRST}/README.md)"
LATEST = f"[最新版]({p.BLOB}main/README.md)"
DATE = "第2版　2026-12-21\n"


def initial(repo):
    agents = f"{LINK}を適用する。{LATEST}との差分を確認する。\n"
    if repo == SV:
        return {p.AGENTS: agents + "旧 v0 パッケージを取得しない。\n",
                p.TEMPLATE: f"Refs #番号 ID\nEvidence 根拠\nRemaining 残件\n{LINK} ・ 版別方針\n"}
    return {p.AGENTS: agents + "## 完了条件\n\n- 1.x は 1.0.0 と照合。\n",
            p.TEMPLATE: f"## 変更の目的と関連 Issue\n\n## 確認結果\n\n{LINK} ・ 製品契約\n"}


class ProposalTest(unittest.TestCase):
    def test_only_policy_history_determines_revision(self):
        with patch.object(p, "git", side_effect=["false", V2 + "\n", DATE]) as git:
            self.assertEqual(p.revision(), (V2, "第2版"))
            self.assertEqual(git.call_args_list[1].args[-3:], ("HEAD", "--", p.POLICY))
            self.assertEqual(git.call_args_list[-1], call(p.ROOT, "show", f"{V2}:{p.POLICY}"))
        self.assertEqual(p.branch(V2), "automation/policy-222222222222")

    def test_missing_duplicate_or_reversed_history_stops(self):
        for replies in (["true"], ["false", ""], ["false", V2, "第2版"],
                        ["false", V2, DATE * 2], ["false", V2 + "\n" + V3, DATE, DATE],
                        ["false", V2 + "\n" + V3, DATE, DATE.replace("第2版", "第1版")]):
            with self.subTest(replies=replies), patch.object(p, "git", side_effect=replies):
                with self.assertRaises(ValueError):
                    p.revision()

    def test_requires_one_immutable_link_with_matching_path(self):
        self.assertEqual(p.pin(LINK), (p.FIRST, "第1版"))
        for text in ("", LATEST, LINK + LINK, f"<!--\n{LINK}\n-->", f"~~~\n{LINK}\n~~~",
                     LINK.replace(p.FIRST, "main"),
                     LINK.replace(p.FIRST, V2[:12]), LINK.replace("第1版", "第2版"),
                     LINK.replace("README.md", p.POLICY), LINK.replace("github.com", "githubXcom")):
            with self.subTest(text=text), self.assertRaises(ValueError):
                p.pin(text)

    def test_both_products_keep_contracts_and_second_run_is_empty(self):
        for repo in (SV, VC):
            files = initial(repo)
            updated = p.propose(repo, files, V2, "第2版")
            self.assertEqual(files, initial(repo))
            self.assertEqual(set(updated), set(p.FILES))
            for text in updated.values():
                self.assertEqual(p.pin(text), (V2, "第2版"))
                self.assertNotIn("README.md", text)
            self.assertIn(f"[最新版]({p.BLOB}main/policy/development.md)", updated[p.AGENTS])
            self.assertIn(files[p.AGENTS].splitlines()[-1], updated[p.AGENTS])
            self.assertIn(files[p.TEMPLATE].split(" ・ ")[1], updated[p.TEMPLATE])
            self.assertEqual(updated[p.TEMPLATE].count(p.INSTRUCTION), 1)
            for token in ("Refs ", "Evidence ", "Remaining "):
                self.assertEqual(sum(s.startswith(token) for s in updated[p.TEMPLATE].splitlines()), 1)
            for token in ("#7", "Next work", "Next hold", "Revisit", "Result #", "マイルストーン"):
                self.assertEqual(token in updated[p.AGENTS], repo == VC)
            self.assertEqual(p.propose(repo, updated, V2, "第2版"), {})

    def test_partial_adoption_drift_and_rollbacks_stop(self):
        first = initial(VC)
        current = p.propose(VC, first, V2, "第2版")
        for files, sha, edition in (
            ({**first, p.AGENTS: current[p.AGENTS]}, V2, "第2版"),
            ({**first, p.TEMPLATE: "Refs #7\n" + first[p.TEMPLATE]}, V2, "第2版"),
            ({**current, p.TEMPLATE: current[p.TEMPLATE].replace(p.INSTRUCTION, "")}, V2, "第2版"),
            ({**first, p.AGENTS: first[p.AGENTS].replace(LATEST, "")}, V2, "第2版"),
            ({k: v.replace(p.FIRST, V3) for k, v in first.items()}, V2, "第2版"),
            (current, p.FIRST, "第1版"), (current, V3, "第2版"), (current, V2, "第3版"),
            (first, V2[:12], "第2版"), (first, V2, "第02版"), ({**first, "src/file": ""}, V2, "第2版")
        ):
            with self.subTest(sha=sha, edition=edition), self.assertRaises(ValueError):
                p.propose(VC, files, sha, edition)

    def test_later_revision_checks_history_and_only_replaces_pins(self):
        current = p.propose(VC, initial(VC), V2, "第2版")
        with patch.object(p, "history", return_value={"第2版": V2, "第3版": V3}):
            updated = p.propose(VC, current, V3, "第3版")
            self.assertEqual(updated, {k: v.replace("第2版", "第3版").replace(V2, V3)
                                       for k, v in current.items()})
        with patch.object(p, "history", return_value={"第2版": "a" * 40}):
            with self.assertRaises(ValueError):
                p.propose(VC, current, V3, "第3版")

    @patch("quality.propose", return_value={})
    @patch("quality.revision", return_value=V3)
    def test_cli_reads_pinned_files_only_from_captured_head(self, shared, proposed):
        stdout, base, root = io.StringIO(), "b" * 64, Path("product")
        listing = "".join(f"100644 blob {base}\t{k}\n" for k in p.FILES)
        with patch.object(p, "revision", return_value=(V2, "第2版")), redirect_stdout(stdout):
            with patch.object(p, "git", side_effect=[base, listing, *initial(SV).values()]) as git:
                p.main([str(root), SV])
        self.assertEqual(git.call_args_list, [call(root, "rev-parse", "--verify", "HEAD"),
            call(root, "ls-tree", "-r", base, "--", *p.FILES, *p.quality.PATHS)] + [
            call(root, "show", "--no-textconv", f"{base}:{path}") for path in p.FILES])
        self.assertEqual(json.loads(stdout.getvalue()), {
            "sha": V2, "quality": V3, "edition": "第2版", "base": base, "branch": p.branch(V2),
            "files": p.propose(SV, initial(SV), V2, "第2版")})
        proposed.assert_called_once_with(p.ROOT, {}, V3)
