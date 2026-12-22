"""評価済みの共通方針更新を JSON で確認し、--apply の場合のみ製品 PR を作る。"""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

import propose
import quality
import policy_target


REFS = {"StructuralView": "Refs #206 POLICY", "ValueCollections": "Refs #7"}
PATHS = set(propose.FILES) | set(quality.PATHS)
FIELDS = {"design": "AI-Design", "implementation": "AI-Implementation", "tests": "AI-Tests",
          "evidence": "Evidence", "remaining": "Remaining"}
PLACEHOLDER = re.compile(
    r"TODO|TBD|FIXME|placeholder|プレースホルダー|後で記入|あとで記入|未記入|"
    r"(?:記入|入力|記載)してください|<!--|\.\.\.|…{2,}|[○〇×□]{2,}", re.I)


def validate_field(key, value):
    """行単位で監査できる最低限の形式を検査する。影響の判断はレビューで行う。"""
    if (not isinstance(value, str) or value.splitlines() != [value]
            or len(value.strip()) < (1 if key == "remaining" else 10)
            or not re.search(r"[ぁ-んァ-ヶ一-龯]", value) or PLACEHOLDER.search(value)):
        raise ValueError(f"{key} は具体的な日本語で1行にまとめてください（残件以外は10文字以上）")
    return value.strip()


def prepare(repo, plan, review):
    if repo not in REFS:
        raise ValueError("対象外のリポジトリです")
    for key, pattern in (("sha", propose.SHA), ("quality", propose.SHA), ("base", "[a-f0-9]{40}(?:[a-f0-9]{24})?")):
        if not re.fullmatch(pattern, plan[key]) or review.get(key) != plan[key]:
            raise ValueError(f"評価対象の {key} を確認し、最新の差分で再評価してください")
    if not re.fullmatch(propose.EDITION, plan["edition"]):
        raise ValueError("採用版が不正です")
    files = plan["files"]
    if (not isinstance(files, dict) or not files or files.keys() - PATHS
            or any(not isinstance(body, str) or not body.strip() for body in files.values())):
        raise ValueError("変更対象が空または許可範囲外です")

    pins = set(files).intersection(propose.FILES)
    shared = set(files).intersection(quality.PATHS)
    if pins and pins != set(propose.FILES):
        raise ValueError("方針の2ファイルを同時に更新してください")
    branch = propose.branch(plan["sha"]) if pins else "automation/quality-" + plan["quality"][:12]
    if plan["branch"] != branch:
        raise ValueError("更新種別とブランチが一致しません")
    if shared:
        target = quality.snapshot(propose.ROOT, plan["quality"])
        if quality.PATHS[-1] not in shared or any(files[k] != target[k] for k in shared):
            raise ValueError("品質報告の更新内容と正本が一致しません")
    values = {k: validate_field(k, review.get(k)) for k in FIELDS}
    lines = [REFS[repo], f"Policy {plan['sha']}"]
    lines.extend(f"{label} {values[k]}" for k, label in FIELDS.items())
    lines.extend([f"Quality {plan['quality']}", "", "共通開発方針・品質報告の反映状況は "
                  "[Immutive/.github#1](https://github.com/Immutive/.github/issues/1) で追跡します。"])
    title = f"共通開発方針 {plan['edition']}を反映する" if pins else "品質報告の共通実装を更新する"
    return dict(plan, title=title,
                body="\n".join(lines), draft=values["remaining"] != "なし")


def gh(path, data=None):
    args = ["gh", "api", "--hostname", "github.com", path]
    if data is not None:
        args.extend(["--method", "POST", "--input", "-"])
    return json.loads(subprocess.check_output(
        args, input=None if data is None else json.dumps(data).encode()))


def policy_head():
    return propose.git(propose.ROOT, "rev-parse", "HEAD").strip()


def submit(repo, plan):
    target = policy_target.read()
    if repo not in ({"Immutive"} if target == "monorepo" else set(REFS)):
        raise ValueError("反映先が有効な監査設定と一致しません")
    root = f"repos/Immutive/{repo}"
    branch, base = plan["branch"], plan["base"]
    main = gh(f"{root}/commits/main")
    if main["sha"] != base:
        raise ValueError("製品の main が更新されました。再評価してください")
    if (gh(f"{root}/pulls?state=all&head=Immutive:{branch}")
            or gh(f"{root}/git/matching-refs/heads/{branch}")):
        raise ValueError(f"{branch} の PR またはブランチが既にあります。既存の内容を確認してください")

    user = gh("user")
    login = user["login"]
    if repo == "ValueCollections" and login != "P-tan":
        raise ValueError("ValueCollections の作業コミット名義を確認してください")
    author = {"name": login, "email": f"{user['id']}+{login}@users.noreply.github.com"}
    base_tree = main["commit"]["tree"]["sha"]
    tree = gh(f"{root}/git/trees", {
        "base_tree": base_tree,
        "tree": [{"path": path, "mode": "100644", "type": "blob", "content": content}
                 for path, content in plan["files"].items()]})
    if tree["sha"] == base_tree:
        raise ValueError("反映する差分がありません")
    commit = gh(f"{root}/git/commits", {
        "message": plan["title"], "parents": [base], "tree": tree["sha"],
        "author": author, "committer": author})
    if gh(f"{root}/git/ref/heads/main")["object"]["sha"] != base:
        raise ValueError("作業中に main が更新されました。再評価してください")
    if gh("repos/Immutive/.github/git/ref/heads/main")["object"]["sha"] != policy_head():
        raise ValueError("方針側の main が更新されました。最新の状態を取得して再評価してください")
    gh(f"{root}/git/refs", {"ref": f"refs/heads/{branch}", "sha": commit["sha"]})
    pr = gh(f"{root}/pulls", {"head": branch, "base": "main", "title": plan["title"],
                             "body": plan["body"], "draft": plan["draft"]})
    return {"url": pr["html_url"], "branch": branch, "commit": commit["sha"]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("checkout")
    parser.add_argument("repo", choices=REFS)
    parser.add_argument("review", type=Path)
    parser.add_argument("--apply", action="store_true", help="gh の認証を使って PR を作成する")
    args = parser.parse_args(argv)
    try:
        review = json.loads(args.review.read_text(encoding="utf-8"))
        if not isinstance(review, dict):
            raise ValueError("評価は JSON オブジェクトで指定してください")
        proposal = subprocess.check_output(
            [sys.executable, str(Path(__file__).with_name("propose.py")), args.checkout, args.repo])
        plan = prepare(args.repo, json.loads(proposal), review)
        result = submit(args.repo, plan) if args.apply else plan
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, subprocess.CalledProcessError, KeyError, TypeError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
