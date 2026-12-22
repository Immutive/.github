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
        self.q = m.quality.revision(m.propose.ROOT)
        self.files = m.quality.snapshot(m.propose.ROOT, self.q)

    def data(self, edition):
        sha = m.propose.history()[edition]
        meta = {"policy": dict(edition=m.propose.edition_number(edition), commit=sha,
                               quality=json.loads(self.files[m.quality.PATHS[-1]]))}
        data = {m.INDEX: json.dumps(meta)}
        link = f"{m.propose.LABEL}{edition}]({m.propose.BLOB}{sha}/{m.propose.POLICY})"
        for prefix in m.PREFIXES:
            for name in m.propose.FILES:
                data[prefix+name] = link
            if prefix:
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
        review.update(base=self.base, sha=self.sha, quality=self.q,
                      products={k: "対象製品の利用例とテストを確認" for k in m.PRODUCTS})
        checked = m.review(plan, review)
        self.assertTrue(checked["draft"])
        for key in ["sha", "quality", "base"]:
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
        review.update(base=self.base, sha=self.sha, quality=self.q,
                      products={k: "対象製品の利用例とテストを確認" for k in m.PRODUCTS})
        with mock.patch.object(m, "checkout", return_value=(self.base, data)), \
             mock.patch.object(m.submit, "gh", return_value={"sha": "d"*64}), \
             mock.patch.object(m.submit, "submit") as submit:
            with self.assertRaisesRegex(ValueError, "Not adopted"):
                m.submit_after_switch(None, review)
            submit.assert_not_called()
