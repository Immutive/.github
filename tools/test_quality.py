import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import quality as q


class QualitySyncTest(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.root), "-c", "user.name=Test",
                                        "-c", "user.email=test@example.invalid", *args]).decode().strip()

    def commit(self, path, data):
        (self.root / path).write_bytes(data.encode())
        self.git("add", "--", path)
        self.git("commit", "-qm", path)
        return self.git("rev-parse", "HEAD")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.git("init", "-q", "--object-format=sha1", "-b", "main")
        (self.root / "quality").mkdir()
        for path in q.SOURCES:
            (self.root / path).write_bytes(b"original\n")
        self.git("add", "quality")
        self.v1 = self.commit(q.SOURCES[0], "品質\n")
        self.initial = q.snapshot(self.root, self.v1)
        self.v2 = self.commit(q.SOURCES[0], "更新\n")

    def test_only_first_parent_source_edits_select_the_version(self):
        self.git("checkout", "-qb", "change")
        side = self.commit(q.SOURCES[1], "side\n")
        self.git("checkout", "-q", "main")
        note = self.commit("quality/README.md", "docs\n")
        self.assertEqual(q.revision(self.root), self.v2)
        self.git("merge", "-q", "--no-ff", "change", "-m", "merge")
        self.assertEqual(q.revision(self.root), self.git("rev-parse", "HEAD"))
        for sha in (note, side, self.v1[:12], "a" * 40, "HEAD"):
            with self.subTest(sha=sha), self.assertRaises(ValueError):
                q.snapshot(self.root, sha)

    def test_bootstrap_requires_the_exact_pilot_files(self):
        pilot = {k: self.initial[k] for k in q.PILOT}
        with self.assertRaises(ValueError):
            q.propose(self.root, pilot, self.v2)
        known = {k: hashlib.sha256(v.encode()).hexdigest() for k, v in pilot.items()}
        with patch.object(q, "PILOT", known):
            change = q.propose(self.root, pilot, self.v2)
            self.assertEqual(set(change), {q.PATHS[0], *q.PATHS[3:]})
            self.assertEqual(q.audit(self.root, pilot | change, self.v2), "一致")

    def test_upgrade_is_minimal_and_repeating_it_is_a_noop(self):
        self.assertEqual(q.audit(self.root, self.initial, self.v2), "旧版")
        change = q.propose(self.root, self.initial, self.v2)
        self.assertEqual(set(change), {q.PATHS[0], q.PATHS[-1]})
        files = self.initial | change
        self.assertEqual(files[q.PATHS[0]], "更新\n")
        self.assertEqual(json.loads(files[q.PATHS[-1]]), {
            "commit": self.v2,
            "files": {name: hashlib.sha256(files[p].encode()).hexdigest()
                      for name, p in zip(q.QUALITY, q.PATHS)}})
        self.assertEqual(q.propose(self.root, files, self.v2), {})
        with self.assertRaises(ValueError):
            q.propose(self.root, files, self.v1)

    def test_tampering_and_mixed_or_missing_files_are_not_repaired(self):
        original = self.initial
        origin = q.PATHS[-1]
        forged = json.loads(original[origin])
        forged["files"][q.QUALITY[0]] = hashlib.sha256(b"local").hexdigest()
        for files in (
            {}, {p: original[p] for p in q.PATHS[:-1]}, original | {"other": "unrelated"},
            original | {q.PATHS[0]: "更新\n"}, original | {origin: "{"},
            original | {origin: original[origin].replace(self.v1, "f" * 40)},
            original | {q.PATHS[0]: "local", origin: json.dumps(forged, sort_keys=True, indent=2) + "\n"},
        ):
            with self.subTest(keys=list(files)):
                with self.assertRaises(ValueError):
                    q.propose(self.root, files, self.v2)
                self.assertEqual(q.audit(self.root, files, self.v2), "不一致")

    def test_incomplete_or_shallow_source_is_rejected(self):
        self.git("rm", "-q", q.SOURCES[-1])
        self.git("commit", "-qm", "missing")
        with self.assertRaises(ValueError):
            q.snapshot(self.root, q.revision(self.root))
        with patch.object(q, "_git", return_value="true\n"), self.assertRaises(ValueError):
            q.revision(self.root)
