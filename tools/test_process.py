import unittest
from datetime import date

from process import audit


TODAY = date(2026, 12, 21)
MS = {"number": 6, "state": "open", "due_on": "2026-12-21T07:00:00Z"}
SV = "StructuralView"
VC = "ValueCollections"
ACTIVE = "<!-- immutive:active -->\n- #13 品質\n- #18 任意支援\n<!-- /immutive:active -->"
ROADMAP = "<!-- sv:roadmap -->\n- #171 編集（#248 も参照）\n<!-- /sv:roadmap -->"


def row(n, body, milestone=None, **extra):
    return dict(number=n, state="open", body=body, milestone=milestone, **extra)


def sv():
    return [row(16, "Next work 受入\n" + ROADMAP, MS),
            row(171, "Parent #16\nNext decision #248 を判定", MS),
            row(248, "Parent #171\nNext reader 評価", MS)]


def vc():
    return [row(7, ACTIVE + "\n- #14 完了"),
            row(13, "Next work 検証"), row(18, "Next hold 設定待ち\r\nRevisit 設定時")]


class ProcessTest(unittest.TestCase):
    def test_sv_only_direct_children_listed(self):
        rows = sv() + [row(260, "Refs #171 HOST\nCloses #248 UI", pull_request={})]
        self.assertEqual(audit(SV, rows, [MS], TODAY), [])
        rows.append(row(250, "Parent #16\nNext device 実測", MS))
        self.assertRegex(" ".join(audit(SV, rows, [MS], TODAY)), "#250.*一覧")

    def test_decision_closure(self):
        for repo, rows, target in [(SV, sv(), 171), (VC, vc(), 13)]:
            with self.subTest(repo=repo):
                rows[1]["body"] = rows[1]["body"].replace("Next work", "Next decision")
                ref = f"Closes #{target} HOST"
                pr = row(310, f"Refs #{target} HOST\n<!-- {ref} -->\n```\n{ref}\n```", pull_request={})
                self.assertEqual(audit(repo, rows + [pr], [MS], TODAY), [])
                pr["body"] += f"\n{ref}\n{ref}"
                warnings = audit(repo, rows + [pr], [MS], TODAY)
                self.assertEqual(len(warnings), 1)
                self.assertIn(f"判断待ちの #{target}", warnings[0])
                rows[1]["body"] = rows[1]["body"].replace("Next decision", "Next work")
                self.assertEqual(audit(repo, rows + [pr], [MS], TODAY), [])

    def test_sv_parent_loop_or_broken_link(self):
        for parent, expected in [(248, "循環"), (404, "Parent"), (16, "一覧")]:
            with self.subTest(parent=parent):
                rows = sv()
                rows[2]["body"] = f"Parent #{parent}\nNext work 検証"
                self.assertIn(expected, " ".join(audit(SV, rows, [MS], TODAY)))
        rows = sv()
        rows[1]["body"] = "Parent #16\nNext work 検討"
        self.assertRegex(" ".join(audit(SV, rows, [MS], TODAY)), "#171.*#248")

    def test_sv_milestone_and_next_required(self):
        rows = sv()
        rows[0].update(milestone=None, body=ROADMAP)
        self.assertEqual(len(audit(SV, rows, [MS], TODAY)), 2)

    def test_sv_cycle_reported_once_and_duplicate_parent_rejected(self):
        rows = sv()
        rows[1]["body"] = "Parent #248\nNext work #248"
        self.assertEqual(" ".join(audit(SV, rows, [MS], TODAY)).count("循環"), 1)
        rows[1]["body"] += "\nParent #16"
        self.assertRegex(" ".join(audit(SV, rows, [MS], TODAY)), "#171.*Parent")

    def test_vc_history_and_optional_milestones(self):
        self.assertEqual(audit(VC, vc() + [row(90, "Refs #7", pull_request={})], [], TODAY), [])

    def test_missing_or_ambiguous_tracker(self):
        for rows in [vc()[1:], [row(7, None)], [row(7, ACTIVE + "\n" + ACTIVE)],
                     [row(7, "~~~\n" + ACTIVE + "\n~~~"), *vc()[1:]]]:
            self.assertIn("#7", " ".join(audit(VC, rows, [], TODAY)))

    def test_duplicate_page_not_counted_as_a_clean_read(self):
        self.assertTrue(audit(VC, vc() + [vc()[-1]], [], TODAY))
        self.assertTrue(audit(SV, sv(), [MS, MS], TODAY))

    def test_stale_duplicate_and_unlisted(self):
        rows = vc()
        rows[0]["body"] = ACTIVE.replace("- #18", "- #13 重複\n- #14")
        warnings = " ".join(audit(VC, rows, [], TODAY))
        for pattern in ["#13.*重複", "#14", "#18.*一覧"]:
            self.assertRegex(warnings, pattern)

    def test_next_and_revisit(self):
        for body in [None, "Next done 完了", "Next work ", "Next hold 保留",
                     "Next work 確認\nNext hold", "Next hold 待ち\nRevisit",
                     "Next work 検査\nNext work 再検査", "Next hold 保留\n<!--\nRevisit 例\n-->"]:
            rows = vc()
            rows[2]["body"] = body
            self.assertRegex(" ".join(audit(VC, rows, [], TODAY)), "#18.*(Next|Revisit)")

    def test_pr_needs_open_issue_and_no_payload_in_report(self):
        for body in [None, "~~~\nRefs #7\n~~~", "<!--\nCloses #13\n-->", "Refs #14",
                     "Refs #90", "Refs #7\nRefs #99", "Refs #" + "1" * 5000]:
            rows = vc() + [row(90, (body or "") + "\n@private", pull_request={})]
            warnings = " ".join(audit(VC, rows, [], TODAY))
            self.assertIn("#90", warnings)
            self.assertNotIn("@private", warnings)

    def test_milestone_expiry_is_utc_date_and_once_per_milestone(self):
        yesterday = dict(MS, due_on="2026-12-20T23:59:59Z")
        closed = dict(yesterday, state="closed")
        self.assertEqual(len(audit(SV, sv(), [yesterday], TODAY)), 1)
        self.assertEqual(len(audit(SV, sv(), [closed], TODAY)), 3)
        self.assertEqual(len(audit(SV, sv(), [], TODAY)), 3)
        self.assertEqual(audit(VC, vc(), [closed], TODAY), [])
        rows = vc() + [row(90, "Refs #7", closed, pull_request={})]
        self.assertRegex(" ".join(audit(VC, rows, [closed], TODAY)), "#90.*終了済み")


class ProgressTests(unittest.TestCase):
    def test_only_open_issues_are_grouped(self):
        from process import progress
        lines = progress(SV, sv() + [row(123, "Refs #171", pull_request={})], [MS])
        self.assertIn("milestone/", lines[0])
        self.assertIn("初見評価待ち", "".join(lines))
        self.assertNotIn("123", "".join(lines))

    def test_no_milestone_implied_for_maintenance(self):
        from process import progress
        groups = progress(VC, vc(), [])
        self.assertEqual(len(groups), 1)
        self.assertIn("未設定", groups[0])
        self.assertIn("/issues/18", groups[0])
        self.assertIn("保留", groups[0])
        self.assertNotIn("milestone/", groups[0])

    def test_empty_open_milestone_and_private_content(self):
        from process import progress
        rows = [row(42, "Next decision @private", MS), row(44, "Next hold example", MS)]
        groups = progress(SV, rows, [MS, dict(MS, number=12), dict(MS, number=17, state="closed")])
        self.assertEqual(len(groups), 2)
        self.assertIn("判断待ち", "".join(groups))
        self.assertIn("未完了 Issue 0 件", "".join(groups))
        self.assertNotIn("@private", "".join(groups))
        self.assertNotIn("milestone/17", "".join(groups))


if __name__ == "__main__":
    unittest.main()
