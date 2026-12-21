"""Read public product metadata. The sole write target is Immutive/.github#1."""
import argparse
import base64
import json
import os
import re
import subprocess
from datetime import datetime, timezone
from urllib.parse import quote

import process
import quality
from propose import BLOB, FILES, POLICY, REPOS, ROOT, SHA, branch, git, pin, revision, check_adoption
from submit import FIELDS, validate_field

ORG = "repos/Immutive/.github"
TRACKER = f"{ORG}/issues/1"
BEGIN, END = "<!-- immutive:audit -->", "<!-- /immutive:audit -->"
PRODUCT = {"StructuralView": (206, "verify.yml"), "ValueCollections": (7, "ci.yml")}
SKILL = ".agents/skills/immutive-development/SKILL.md"
READ_ERRORS = (OSError, subprocess.SubprocessError, KeyError, TypeError, ValueError)


def api(path, *, pages=False, change=None, timeout=90):
    args = ["gh", "api", path]
    if pages:
        # gh 2.46 でもページ境界を保持する。空配列と取得漏れを区別する。
        args.extend(["--paginate", "--jq", "@json"])
    if change is not None:
        if path != TRACKER or pages:
            raise ValueError("監査の書き込み先が不正です")
        args.extend(["-X", "PATCH", "--input", "-"])
    output = subprocess.check_output(
        args, text=True, input=json.dumps(change) if change is not None else None, timeout=timeout)
    if not pages:
        return json.loads(output)
    data = [json.loads(line) for line in output.strip().split("\n")]
    if not all(isinstance(page, list) for page in data):
        raise ValueError("一覧の取得に失敗しました")
    return [item for page in data for item in page]


def skill_status(root, head, agents):
    """製品の固定リンクと手元のコピーを、手順だけの変更履歴と照合する。"""
    label = "[共通開発手順]("
    body = process.prose(agents)
    if label not in body and SKILL not in body:
        return "未採用"
    match = re.search(r"^" + re.escape(label + BLOB) + f"({SHA})/" + re.escape(SKILL + ")"), body, re.M)
    if body.count(label) != 1 or not match:
        return "固定リンクの不備"
    sha = match[1]
    revisions = git(ROOT, "log", "--first-parent", "--format=%H", "HEAD", "--", SKILL).splitlines()
    if sha not in revisions:
        return "固定リンクの不備"
    file = api(root + f"contents/{SKILL}?ref={head}")
    if base64.b64decode(file["content"]).decode() != git(ROOT, "show", f"{sha}:{SKILL}"):
        return "採用版と差異あり"
    return f"{sha[:12]} " + ("一致" if sha == revisions[0] else "旧版")


def reviewed(body, sha, target):
    body = process.prose(body)
    if re.findall(r"^Policy (.+)$", body, re.M) != [sha]:
        return False
    if not re.search(rf"^Refs #{target}" + (r" POLICY" if target == 206 else "") + "$", body, re.M):
        return False
    for field, name in FIELDS.items():
        lines = re.findall(rf"^{name} (.+)$", body, re.M)
        try:
            if len(lines) != 1 or validate_field(field, lines[0]) != lines[0]:
                return False
        except ValueError:
            return False
    return True


def status(repo, sha, edition, pins, pulls, issues, runs):
    target = PRODUCT[repo][0]
    if len(pulls) != 1:
        return ("更新 PR の重複を確認" if pulls else "更新 PR が必要"), False
    pr = pulls[0]
    n = int(pr["number"])
    link = f"[PR #{n}](https://github.com/Immutive/{repo}/pull/{n})"
    if not pr.get("merged_at") and pr["state"] == "closed":
        return f"{link} 未統合・判断を確認", False
    if not reviewed(pr["body"], sha, target):
        return f"{link} 版・影響評価・検証記録を確認", False
    if not re.search(r"^Remaining なし$", process.prose(pr["body"]), re.M):
        return f"{link} 残件あり", False
    if not pr.get("merged_at"):
        return f"{link} 統合待ち", False
    if pins != [(sha, edition)] * len(FILES):
        return f"{link} 採用版が不一致", False
    result = next((i for i in issues if i["number"] == target and "pull_request" not in i), None)
    if not result or not re.search(rf"^Result #{n} +\S", process.prose(result["body"]), re.M):
        return f"{link} [#{target}](https://github.com/Immutive/{repo}/issues/{target}) に結果未記録", False
    matches = [r for r in runs if r["head_sha"] == pr["merge_commit_sha"] and
               r["head_branch"] == "main" and r["event"] == "push"]
    if not matches:
        return f"{link} 統合 CI 未確認", False
    latest = max(matches, key=lambda r: r["id"])
    ci = f"[統合 CI](https://github.com/Immutive/{repo}/actions/runs/{int(latest['id'])})"
    if latest["status"] != "completed" or latest["conclusion"] != "success":
        return f"{link} {ci} を確認", False
    return f"反映済み ・ {link} ・ {ci}", True


def quality_status(root, head):
    # 製品側のコードは実行しない。ファイルの出所記録だけで一致と判断しない。
    sha = quality.revision(ROOT)
    listing = api(root + f"contents/eng/quality?ref={head}")
    files = {}
    if not isinstance(listing, list):
        raise ValueError("品質報告の一覧を取得できません")
    for item in listing:
        path = item["path"]
        if path in quality.PATHS:
            if item["type"] != "file" or path in files:
                return "ファイル構成の不備"
            info = api(root + f"contents/{path}?ref={head}")
            if "target" in info or info.get("encoding") != "base64":
                return "ファイル形式の不備"
            files[path] = base64.b64decode(info["content"]).decode()
    return f"{sha[:12]} {quality.audit(ROOT, files, sha)}"


def inspect(repo, sha, edition, today):
    root = f"repos/Immutive/{repo}/"
    # The issues endpoint may include PRs or lag behind the pulls endpoint.
    issues = [i for i in api(root + "issues?state=open&per_page=100", pages=True)
              if "pull_request" not in i]
    opened = api(root + "pulls?state=open&per_page=100", pages=True)
    rows = issues + [dict(p, pull_request={}) for p in opened]
    milestones = api(root + "milestones?state=all&per_page=100", pages=True)
    warnings = process.audit(repo, rows, milestones, today)
    head = api(root + "commits/main")["sha"]
    pins, files = [], []
    for path in FILES:
        content = api(root + f"contents/{path}?ref={head}")["content"]
        files.append(base64.b64decode(content).decode())
        try:
            pins.append(pin(files[-1]))
        except ValueError:
            pins.append(None)
    if pins == [(sha, edition)] * len(FILES):
        try:
            check_adoption(repo, *files)
        except ValueError:
            pins = [None]
    expected = branch(sha)
    pulls = api(root + f"pulls?state=all&base=main&head=Immutive:{quote(expected, safe='')}&per_page=100",
                pages=True)
    pulls = [p for p in pulls if p["head"]["ref"] == expected and
             p["head"]["label"] == f"Immutive:{expected}" and p["base"]["ref"] == "main"]
    runs = []
    if len(pulls) == 1 and pulls[0].get("merged_at"):
        workflow, commit = PRODUCT[repo][1], pulls[0]["merge_commit_sha"]
        runs = api(root + f"actions/workflows/{workflow}/runs?event=push&head_sha={commit}")["workflow_runs"]
        # A completed tracking issue is absent from the active list. Keep its historical proof.
        target = PRODUCT[repo][0]
        if not any(i["number"] == target for i in issues):
            issues = issues + [api(root + f"issues/{target}")]
    verdict, ok = status(repo, sha, edition, pins, pulls, issues, runs)
    if not ok and any(item is None for item in pins):
        verdict += "・固定リンクまたは運用欄の不備"
    count = len(rows) - len(opened)
    for pr in opened:
        ref = pr["head"]["ref"]
        if re.fullmatch(r"automation/policy-[0-9a-f]{12}", ref) and ref != expected:
            warnings.append(f"PR #{int(pr['number'])} は以前の方針の更新候補です")
    summary = f"未完了 Issue {count} ・ 未統合 PR {len(opened)} ・ マイルストーン全 {len(milestones)}"
    try:
        skill = skill_status(root, head, files[0])
    except READ_ERRORS:
        skill = None
    try:
        shared = quality_status(root, head)
    except READ_ERRORS:
        shared = None
    return verdict, ok, summary, warnings, process.progress(repo, rows, milestones), skill, shared


def report(sha, edition, now, changed):
    lines = [f"### [共通開発方針 {edition}](https://github.com/Immutive/.github/blob/{sha}/{POLICY})",
             "", "| 対象 | 方針の反映 | 管理項目の監査 |", "|---|---|---|"]
    notes, groups = [], []
    errors = False
    for repo in REPOS:
        url = f"https://github.com/Immutive/{repo}"
        try:
            verdict, ok, summary, warnings, progress, skill, shared = inspect(repo, sha, edition, now.date())
        except READ_ERRORS as exc:
            print(f"::error::{repo} 取得または解析に失敗 ({type(exc).__name__})")
            lines.append(f"| {repo} | 未確認 | 取得失敗・再実行が必要 |")
            errors = True
            continue
        groups.extend(progress)
        if skill is None:
            print(f"::error::{repo} 開発手順の取得または解析に失敗")
            errors = True
        elif not skill.endswith(" 一致"):
            warnings.append("共通開発手順の固定版と配置を確認してください")
        if shared is None:
            print(f"::error::{repo} 品質報告の正本または製品の取得に失敗")
            errors = True
        elif not shared.endswith(" 一致"):
            warnings.append("品質報告の固定版と配置を確認してください")
        if not ok and (now - changed).days >= 7:
            verdict += "・改訂後7日以上"
        if not ok or warnings:
            print(f"::warning::{repo} 方針または管理項目の確認が必要です")
        lines.append(f"| [{repo}]({url}) | {verdict} | {summary} ・ 開発手順 {skill or '未確認'} ・ 品質報告 {shared or '未確認'} ・ 指摘 {len(warnings)} |")
        for warning in warnings[:20]:
            message = re.sub(r"#([0-9]+)", rf"[#\1]({url}/issues/\1)", warning)
            notes.append(f"- {repo}　{message}")
        if len(warnings) > 20:
            notes.append(f"- {repo}　ほか {len(warnings)-20} 件。ローカルで再監査してください。")
            print("\n".join(warnings[20:]))
    run = os.getenv("GITHUB_RUN_ID", "")
    log = f" ・ [実行記録](https://github.com/Immutive/.github/actions/runs/{run})" if run.isdigit() else ""
    if notes:
        lines.extend(["", *notes])
    if groups:
        lines.extend(["", "#### マイルストーン別の未完了 Issue", ""])
        lines.extend("- " + g for g in groups[:24])
        if len(groups) > 24:
            lines.append(f"- 残り {len(groups)-24} グループは実行ログを参照してください。")
            print("\n".join(groups[24:]))
    lines.extend(["", f"監査日時　{now:%Y-%m-%d %H:%M} UTC{log}"])
    return "\n".join(lines), errors


def publish(message):
    issue = api(TRACKER)
    body = issue["body"]
    if ("pull_request" in issue or body.count(BEGIN) != 1 or body.count(END) != 1
            or body.index(BEGIN) > body.index(END)):
        raise ValueError("追跡 Issue の監査欄を一意に識別できません")
    updated = body.partition(BEGIN)[0] + BEGIN + "\n" + message + "\n" + END + body.partition(END)[2]
    if updated == body and issue["state"] == "open":
        return
    if api(TRACKER)["body"] != body:
        raise RuntimeError("Issue が変更されました。更新を中止します")
    saved = api(TRACKER, change={"body": updated, "state": "open"})
    if saved["body"] != updated or saved["state"] != "open":
        raise RuntimeError("監査結果の記録に失敗しました")


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    sha, edition = revision()
    if args.check:
        shared = quality.revision(ROOT)
        quality.snapshot(ROOT, shared)
        print(edition, sha, "quality", shared)
        return
    changed = int(subprocess.check_output(["git", "show", "-s", "--format=%ct", sha]))
    message, errors = report(sha, edition, datetime.now(timezone.utc), datetime.fromtimestamp(changed, timezone.utc))
    print(message)
    if args.publish:
        import cycle
        message += "\n\n" + cycle.weekly(api, PRODUCT)
        publish(message)
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
