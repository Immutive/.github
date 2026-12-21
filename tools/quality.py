"""品質報告の正本と、製品に固定したコピーを照合する。製品のコードは実行しない。"""
import hashlib
import json
import re
import subprocess


QUALITY = ("report.py", "schema.json", "test_report.py", "test_origin.py")
PATHS = tuple("eng/quality/" + name for name in QUALITY) + ("eng/quality/origin.json",)
SOURCES = tuple("quality/" + name for name in QUALITY)
# P0〜P1 の両製品で同一の3ファイルだけを、出所記録なしでの初回移行対象とする。
PILOT = {
    PATHS[0]: "a529cae9061cccea839bf65d4b42a42ac551746df1efc1d6763ec05b04a675e1",
    PATHS[1]: "c0ef9a070d1cd458b5d4513aeb8768bcd9bc269c224044fdf23da6990272927a",
    PATHS[2]: "15a5c13167782e723768630d7d1c068a51a83c58334e05fd63c7dae8d52c4dce",
}


def _git(root, *args):
    return subprocess.check_output(["git", "--no-replace-objects", "-C", str(root), *args]).decode()


def _history(root):
    if _git(root, "rev-parse", "--is-shallow-repository").strip() != "false":
        raise ValueError("品質報告の全履歴が必要です（fetch-depth: 0）")
    commits = _git(root, "log", "--first-parent", "--format=%H", "HEAD", "--", *SOURCES).splitlines()
    if not commits or not all(re.fullmatch("[0-9a-f]{40}", c) for c in commits):
        raise ValueError("品質報告の変更履歴を確認できません")
    return commits


def revision(root):
    return _history(root)[0]


def _digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def snapshot(root, sha):
    if sha not in _history(root):
        raise ValueError("品質報告の正本を変更した第1親上のコミットではありません")
    entries = _git(root, "ls-tree", sha, "--", *SOURCES).splitlines()
    if len(entries) != len(SOURCES) or any(not e.startswith("100644 blob ") for e in entries):
        raise ValueError("品質報告の正本には通常ファイル4件が必要です")
    files = {path: _git(root, "cat-file", "blob", f"{sha}:{src}")
             for path, src in zip(PATHS, SOURCES)}
    origin = {"commit": sha, "files": {name: _digest(files[p]) for name, p in zip(QUALITY, PATHS)}}
    files[PATHS[-1]] = json.dumps(origin, sort_keys=True, indent=2) + "\n"
    return files


def propose(root, files, sha):
    """更新前の全ファイルを既知の版と照合する。混在や独自編集を上書きしない。"""
    if sha != revision(root):
        raise ValueError("品質報告の更新先が最新版と一致しません")
    target = snapshot(root, sha)
    if set(files) == set(PILOT):
        if any(_digest(files[p]) != expected for p, expected in PILOT.items()):
            raise ValueError("品質報告の試行版に独自の変更があります")
    elif set(files) == set(PATHS):
        origin = json.loads(files[PATHS[-1]])
        if not isinstance(origin, dict):
            raise ValueError("品質報告の出所を確認できません")
        old = origin.get("commit")
        if files != (target if old == sha else snapshot(root, old)):
            raise ValueError("品質報告のコピーが採用時の正本と一致しません")
    else:
        raise ValueError("品質報告のファイル構成を確認してください")
    return {path: text for path, text in target.items() if files.get(path) != text}


def audit(root, files, sha):
    try:
        return "旧版" if propose(root, files, sha) else "一致"
    except (OSError, ValueError, subprocess.CalledProcessError):
        return "不一致"
