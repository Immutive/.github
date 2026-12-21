"""本文と共通実装の変更は同じ経路で扱う。配布する4ファイル自体の検査も行う。"""
import base64
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import audit
import propose
import quality
import submit
from test_propose import initial, SV, V2, V3
from test_submit import REVIEW


class SyncTests(unittest.TestCase):
    def test_policy_and_independent_quality_updates(self):
        changed = {quality.PATHS[-1]: "記録", quality.PATHS[0]: "正本"}
        local = initial(SV)
        current = propose.propose(SV, local, V2, "第2版")
        review = dict(REVIEW, sha=V2, quality=V3)
        with patch.object(propose, "revision", return_value=(V2, "第2版")), \
             patch.object(quality, "revision", return_value=V3), \
             patch.object(quality, "snapshot", return_value=changed), \
             patch.object(quality, "propose", return_value=changed) as update:
            for files, kind in ((local, "policy"), (current, "quality")):
                p = propose.plan(SV, review["base"], files)
                self.assertEqual(p["branch"], "automation/" + kind + "-" + (V2 if kind == "policy" else V3)[:12])
                self.assertEqual(p["files"], (current | changed) if kind == "policy" else changed)
                self.assertIn("Quality " + V3, submit.prepare(SV, p, review)["body"])
                for wrong in (dict(review, quality=V2), dict(review, sha=V3)):
                    self.assertRaises(ValueError, submit.prepare, SV, p, wrong)
                for invalid in ({quality.PATHS[0]: "正本"}, changed | {quality.PATHS[0]: "改変"},
                                changed | {"eng/quality/invariants.py": "製品固有"}):
                    self.assertRaises(ValueError, submit.prepare, SV, dict(p, files=invalid), review)
            update.return_value = {}
            result = propose.plan(SV, review["base"], current)
            self.assertFalse(result["files"])
            self.assertIsNone(result["branch"])
            self.assertRaises(ValueError, submit.prepare, SV, result, review)

    def test_product_tree_rejects_symlink_and_missing_pins(self):
        for listing in ("", "120000 blob x\\tAGENTS.md", "100644 blob x\\tother.py"):
            with patch.object(propose, "git", return_value=listing):
                self.assertRaises(ValueError, propose.product_files, ".", V2)

    def test_audit_checks_the_pinned_product_only(self):
        paths = [{"path": p, "type": "file"} for p in quality.PATHS]
        def read(url):
            self.assertTrue(url.endswith("?ref=" + V2))
            if "/quality?" in url:
                return paths + [{"path": "eng/quality/other.py", "type": "file"}]
            return {"encoding":"base64", "content":base64.b64encode(b"old").decode()}
        with patch.object(audit, "api", side_effect=read), patch.object(quality, "revision", return_value=V3), \
             patch.object(quality, "audit", return_value="旧版") as check:
            self.assertEqual(audit.quality_status("product/", V2), V3[:12] + " 旧版")
            check.assert_called_once_with(audit.ROOT, dict.fromkeys(quality.PATHS, "old"), V3)

    def test_local_copy_and_tampering(self):
        # 編集中の作業ツリーのコピーを作り、ネットワークなしで製品と同じ入口を実行する。
        import hashlib
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            hashes = {}
            for name in quality.QUALITY:
                raw = (propose.ROOT / "quality" / name).read_bytes().replace(b"\r\n", b"\n")
                (root / name).write_bytes(raw)
                hashes[name] = hashlib.sha256(raw).hexdigest()
            manifest = root / "origin.json"
            manifest.write_text(json.dumps(dict(commit=V2, files=hashes)))
            subprocess.run([sys.executable, "-m", "unittest", "discover"], cwd=root, check=True)
            for name in (*quality.QUALITY, "origin.json"):
                path = root / name
                before = path.read_bytes()
                path.write_bytes(before + b"\n# unexpected edit")
                result = subprocess.run([sys.executable, "test_origin.py"], cwd=root, capture_output=True)
                self.assertNotEqual(result.returncode, 0)
                path.write_bytes(before)
