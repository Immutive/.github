import json
from unittest import TestCase, mock
import monorepo as m


class Adoption(TestCase):
    def setUp(self):
        # Use the real history and the organization's current immutable quality snapshot.
        history = m.propose.history()
        self.old, self.current = list(history)[-2:]
        self.sha = history[self.current]
        self.base = "c"*64
        self.skill, self.older_skill = m.skill_history()[:2]
        self.q = m.quality.revision(m.propose.ROOT)
        self.files = m.quality.snapshot(m.propose.ROOT, self.q)

    def data(self, edition, skill=None):
        skill = skill or self.skill
        sha = m.propose.history()[edition]
        meta = {"policy": dict(edition=m.propose.edition_number(edition), commit=sha,
                               quality=json.loads(self.files[m.quality.PATHS[-1]]))}
        data = {m.INDEX: json.dumps(meta)}
        link = f"{m.propose.LABEL}{edition}]({m.propose.BLOB}{sha}/{m.propose.POLICY})"
        for prefix in m.PREFIXES:
            for name in m.propose.FILES:
                data[prefix+name] = link
            if prefix:
                data[prefix+m.propose.AGENTS] += "\n" + m.skill_link(skill) + " 製品の固有手順\n"
                data[prefix+m.SKILL] = m.quality._git(m.propose.ROOT, "cat-file", "blob", skill+":"+m.SKILL)
                data.update({prefix+p: v for p, v in self.files.items()})
        return data

    def test_update_once(self):
        data = self.data(self.old)
        plan = m.reconcile(self.base, data)
        self.assertEqual(len(plan["files"]), 7)
        self.assertFalse(m.reconcile(self.base, data | plan["files"])["files"])
        with self.assertRaises(ValueError):
            m.review(plan, {})
        review = {k: "対象の利用条件と生成物を確認しました" for k in m.submit.FIELDS}
        review.update(base=self.base, sha=self.sha, quality=self.q, skill=self.skill,
                      products={k: "対象製品の利用例とテストを確認" for k in m.PRODUCTS})
        checked = m.review(plan, review)
        self.assertTrue(checked["draft"])
        self.assertIn("Skill " + self.skill, checked["body"].splitlines())
        with self.assertRaisesRegex(ValueError, "Stale assessment"):
            m.review(plan, {k: v for k, v in review.items() if k != "skill"})
        for key in ["sha", "quality", "skill", "base"]:
            with self.assertRaises(ValueError):
                m.review(plan, review | {key: "0"*40})
        del review["products"]["invariants"]
        with self.assertRaises(ValueError):
            m.review(plan, review)

    def test_no_local_overwrites(self):
        data = self.data(self.current)
        self.assertFalse(m.reconcile(self.base, data)["files"])
        for name in ["AGENTS.md", "products/StructuralView/eng/quality/report.py",
                     "products/ValueCollections/eng/quality/origin.json"]:
            with self.assertRaises(ValueError):
                m.reconcile(self.base, data | {name: data[name] + data[name]})

    def test_update_skill_on_its_own_or_with_policy(self):
        for edition, count in ((self.current, 4), (self.old, 9)):
            with self.subTest(edition=edition):
                data = self.data(edition, self.older_skill)
                plan = m.reconcile(self.base, data)
                self.assertEqual(len(plan["files"]), count)
                self.assertEqual(plan["skill"], self.skill)
                self.assertTrue(plan["branch"].endswith("-" + self.skill[:12]))
                expected = self.data(self.current)
                updated = data | plan["files"]
                for prefix in m.PREFIXES[1:]:
                    for name in (m.propose.AGENTS, m.SKILL):
                        self.assertEqual(updated[prefix+name], expected[prefix+name])
                self.assertFalse(m.reconcile(self.base, updated)["files"])

    def test_reject_untrusted_or_edited_skill(self):
        current = self.data(self.current)
        old = self.data(self.current, self.older_skill)
        for prefix in m.PREFIXES[1:]:
            agents, copy = prefix+m.propose.AGENTS, prefix+m.SKILL
            for changes in ({copy: current[copy]+"edited"}, {copy: old[copy]},
                            {agents: old[agents], copy: old[copy]},
                            {agents: current[agents].replace(self.skill, "0"*40)},
                            {agents: current[agents]+"\n"+m.skill_link(self.skill)},
                            {agents: current[agents].replace(m.skill_link(self.skill),
                                                            "<!-- "+m.skill_link(self.skill)+" -->")}):
                with self.assertRaises(ValueError):
                    m.reconcile(self.base, current | changes)
            with self.assertRaises(ValueError):
                m.reconcile(self.base, old | {copy: old[copy]+"edited"})

    def test_old_quality(self):
        history = m.quality._history(m.propose.ROOT)
        old = next((h for h in history[1:] if len(m.quality._git(
            m.propose.ROOT, "ls-tree", h, "--", *m.quality.SOURCES).splitlines()) == 4), None)
        if old is None:
            # Initial rollout. Model a change in one canonical file with the real diff engine.
            current = self.files
            fresh = dict(current)
            fresh[m.quality.PATHS[0]] += "\n# test only\n"
            record = json.loads(fresh[m.quality.PATHS[-1]])
            record["commit"] = "e"*40
            record["files"]["report.py"] = m.quality._digest(fresh[m.quality.PATHS[0]])
            fresh[m.quality.PATHS[-1]] = json.dumps(record)
            data = self.data(self.current)
            with mock.patch.object(m.quality, "revision", return_value=record["commit"]), \
                 mock.patch.object(m.quality, "snapshot", side_effect=lambda _, sha: fresh if sha == record["commit"] else current):
                plan = m.reconcile(self.base, data)
                self.assertEqual(5, len(plan["files"]))
                self.assertFalse(m.reconcile(self.base, data | plan["files"])["files"])
        else:
            self.files = m.quality.snapshot(m.propose.ROOT, old)
            data = self.data(self.current)
            plan = m.reconcile(self.base, data)
            self.assertIn(m.INDEX, plan["files"])
            self.assertFalse(m.reconcile(self.base, data | plan["files"])["files"])

    def test_apply_rejects_non_main(self):
        data = self.data(self.old)
        review = {k: "根拠と更新対象の影響を確認済み" for k in m.submit.FIELDS}
        review.update(base=self.base, sha=self.sha, quality=self.q, skill=self.skill,
                      products={k: "対象製品の利用例とテストを確認" for k in m.PRODUCTS})
        with mock.patch.object(m, "checkout", return_value=(self.base, data)), \
             mock.patch.object(m.submit, "gh", return_value={"sha": "d"*64}), \
             mock.patch.object(m.submit, "submit") as submit:
            with self.assertRaisesRegex(ValueError, "Not adopted"):
                m.submit_after_switch(None, review)
            submit.assert_not_called()

class Reporting(TestCase):
    def test_current_pending_duplicate_and_stale(self):
        import monorepo_audit as writer
        plan = dict(base="d"*64, files={}, edition="第7版", sha="a"*40,
                    quality="b"*40, skill="c"*40, branch="automation/adopt-a")
        pulls = []

        def fetch(url, pages=False):
            if pages:
                return pulls
            return {"sha": "d"*64}

        self.assertFalse(writer.report(plan, fetch)[1])
        plan["files"] = {"AGENTS.md": "ignored"}
        self.assertTrue(writer.report(plan, fetch)[1])
        for number in (1, 2):
            pulls.append({"number": number, "head": {"repo": {"full_name": "Immutive/Immutive"},
                                                       "ref": plan["branch"]}})
        message, pending = writer.report(plan, fetch)
        self.assertTrue(pending)
        self.assertIn("重複", message)
        self.assertNotIn("ignored", message)
        with self.assertRaisesRegex(ValueError, "destination main"):
            writer.report(plan | {"base": "0"*64}, fetch)

    def test_preparation_cannot_publish(self):
        import monorepo_audit as writer
        with mock.patch.dict("os.environ", {}, clear=True), \
             mock.patch("sys.argv", ["monorepo_audit", ".", "--publish"]), \
             mock.patch.object(writer.audit, "publish") as publish:
            with self.assertRaisesRegex(ValueError, "active policy branch"):
                writer.main()
            publish.assert_not_called()
