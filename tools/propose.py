"""製品 HEAD の固定文書と品質報告ファイルを読み、方針採用 PR に必要な差分だけを JSON で返す。"""
import argparse
import json
from pathlib import Path
import re
import subprocess

import quality
from process import prose

ROOT = Path(__file__).resolve().parents[1]
REPOS = ("StructuralView", "ValueCollections")
AGENTS, TEMPLATE = FILES = ("AGENTS.md", ".github/pull_request_template.md")
POLICY = "policy/development.md"
FIRST = "50e00a3130f13f6956a0cfc5e5eecbd9875d9de1"
BLOB = "https://github.com/Immutive/.github/blob/"
SHA = r"[0-9a-f]{40}"
EDITION = r"第([1-9][0-9]*)版"
LABEL = "[Immutive 共通開発方針 "
INSTRUCTION = f"<!-- 方針改訂時は [反映手順]({BLOB}main/docs/operations.md) に従う -->"
VC_FIELDS = """Refs <!-- #番号（未完了の Issue） -->

Evidence <!-- 検査名と結果またはリンク -->

Remaining <!-- 残件と追跡先。なければ「なし」 -->"""
VC_RULES = """- #7 の現行一覧（`<!-- immutive:active -->` と `<!-- /immutive:active -->` の間）に未完了の他の Issue を `- #番号 概要` で1件ずつ記載する。対象版を決めた場合のみマイルストーンを設定する。
- 各 Issue に受入条件と `Next work 次の作業` を記載する。保留時は `Next hold 理由` に変更し、別の行に `Revisit 再開条件` を記載する。各項目は行頭から書く。
- PR に追跡先、検証根拠、残件を記載する。統合後は対象 Issue に `Result #PR番号 結果と残件` を追記し、終了時は根拠を残して #7 の現行一覧を更新する。"""


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args]).decode("utf-8")


def history() -> dict[str, str]:
    """本文に変更のない運用コミットを採用対象に含めない。"""
    if git(ROOT, "rev-parse", "--is-shallow-repository").strip() != "false":
        raise ValueError("方針の全履歴が必要です（fetch-depth: 0）")
    revisions = {"第1版": FIRST}
    commits = git(ROOT, "log", "--first-parent", "--reverse", "--format=%H", "HEAD", "--", POLICY).splitlines()
    if not commits:
        raise ValueError("方針本文のコミットがありません")
    previous = 1
    for sha in commits:
        body = git(ROOT, "show", f"{sha}:{POLICY}")
        editions = re.findall(rf"^{EDITION}　[0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}$", body, re.M)
        if len(editions) != 1:
            raise ValueError("方針本文の版が一意ではありません")
        if int(editions[0]) <= previous:
            raise ValueError("方針変更時は版を上げてください")
        previous = int(editions[0])
        revisions[f"第{previous}版"] = sha
    return revisions


def revision() -> tuple[str, str]:
    editions = history()
    edition = next(reversed(editions))
    return editions[edition], edition


def branch(sha: str) -> str:
    if not re.fullmatch(SHA, sha):
        raise ValueError("方針の完全なコミット SHA が必要です")
    return "automation/policy-" + sha[:12]


def edition_number(edition):
    match = re.fullmatch(EDITION, edition)
    if not match:
        raise ValueError("版の表記を確認してください")
    return int(match[1])


def pin(text: str) -> tuple[str, str]:
    pattern = "^" + re.escape(LABEL) + rf"{EDITION}\]\({re.escape(BLOB)}({SHA})/([^)]+)\)"
    match = re.search(pattern, prose(text), re.M)
    if text.count(LABEL) != 1 or not match or match[3] != ("README.md" if match[1] == "1" else POLICY):
        raise ValueError("方針の採用版と固定リンクを1件指定してください")
    return match[2], f"第{match[1]}版"


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"更新位置を一意に特定できません。{old}")
    return text.replace(old, new)


def check_adoption(repo, agents, template):
    if template.count(INSTRUCTION) != 1:
        raise ValueError("PR テンプレートに反映手順が必要です")
    fields = prose(template)
    for field in ("Refs", "Evidence", "Remaining"):
        if len(re.findall(rf"^{field}(?: |$)", fields, re.M)) != 1:
            raise ValueError(f"PR テンプレートの {field} 入力欄を確認してください")
    if repo == "ValueCollections" and not all(
            token in agents for token in ("#7", "immutive:active", "Next hold", "Revisit", "Result #")):
        raise ValueError("ValueCollections の進捗管理手順を確認してください")


def propose(repo, files, sha, edition) -> dict[str, str]:
    if repo not in REPOS or set(files) != set(FILES):
        raise ValueError("対象リポジトリとファイルを確認してください")
    branch(sha)
    old, previous = pin(files[AGENTS])
    if pin(files[TEMPLATE]) != (old, previous):
        raise ValueError("AGENTS.md と PR テンプレートの採用版が異なります")
    before, after = edition_number(previous), edition_number(edition)
    if before > after or (before == after and old != sha) or (before < after and old == sha):
        raise ValueError("版の巻き戻し、または版と SHA の不一致があります")
    if (before == 1 and old != FIRST) or (1 < before < after and history().get(previous) != old):
        raise ValueError("採用版が方針の変更履歴と一致しません")
    path = "README.md" if before == 1 else POLICY
    current = f"{LABEL}{previous}]({BLOB}{old}/{path})"
    target = f"{LABEL}{edition}]({BLOB}{sha}/{POLICY})"
    latest = f"[最新版]({BLOB}main/{path})"
    agents = replace_once(files[AGENTS], latest, f"[最新版]({BLOB}main/{POLICY})")
    template = files[TEMPLATE]
    if before == 1 and after > 1:
        if INSTRUCTION in template:
            raise ValueError("PR テンプレートに反映手順が既にあります")
        template = replace_once(template, current, INSTRUCTION + "\n\n" + current)
        if repo == "ValueCollections":
            if "immutive:active" in agents or re.search(r"^(Refs|Evidence|Remaining) ", template, re.M):
                raise ValueError("ValueCollections の運用項目が途中まで反映されています")
            agents = replace_once(agents, "## 完了条件\n", "## 完了条件\n\n" + VC_RULES + "\n")
            header = "## 変更の目的と関連 Issue\n"
            template = replace_once(template, header, header + "\n" + VC_FIELDS + "\n")
    if after > 1:
        check_adoption(repo, agents, template)
    if before == after:
        return {}
    return {AGENTS: replace_once(agents, current, target), TEMPLATE: replace_once(template, current, target)}


def product_files(root, base):
    # ls-tree で不在と読み込み失敗を区別し、リンクやサブモジュールの置換を防ぐ。
    paths = FILES + quality.PATHS
    entries = git(root, "ls-tree", "-r", base, "--", *paths).splitlines()
    found = {}
    for entry in entries:
        meta, name = entry.split("\t", 1)
        if not meta.startswith("100644 blob ") or name not in paths or name in found:
            raise ValueError("対象外のファイル種別またはパスです")
        found[name] = git(root, "show", "--no-textconv", f"{base}:{name}")
    if not set(FILES) <= found.keys():
        raise ValueError("製品の方針ファイルが不足しています")
    return found


def plan(repo, base, files):
    sha, edition = revision()
    shared = quality.revision(ROOT)
    changes = propose(repo, {p: files[p] for p in FILES}, sha, edition)
    local = {p: text for p, text in files.items() if p not in FILES}
    updates = quality.propose(ROOT, local, shared)
    name = branch(sha) if changes else "automation/quality-" + shared[:12]
    return dict(sha=sha, edition=edition, base=base, quality=shared,
                branch=name if changes or updates else None, files={**changes, **updates})


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("repo", choices=REPOS)
    args = parser.parse_args(argv)
    try:
        base = git(args.root, "rev-parse", "--verify", "HEAD").strip()
        result = plan(args.repo, base, product_files(args.root, base))
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
