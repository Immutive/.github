"""未完了の Issue・PR と全マイルストーンの週次点検。製品固有の受入検査は各製品に残す。"""
import re
from collections import Counter
from datetime import date


TRACKERS = {"StructuralView": (16, "sv:roadmap"), "ValueCollections": (7, "immutive:active")}
NUMBER = r"([1-9][0-9]{0,17})"
NEXT = {"work": "作業", "decision": "判断待ち", "device": "実機待ち",
        "reader": "初見評価待ち", "hold": "保留"}


def next_step(body):
    steps = re.findall(r"^Next\b(.*)$", body, re.M)
    parts = steps[0].split(maxsplit=1) if len(steps) == 1 else []
    return parts[0] if len(parts) == 2 and parts[0] in NEXT else None


def prose(raw, keep=()):
    """コード例とコメントは追跡情報にしない。"""
    lines = []
    fence = ""
    for line in (raw or "").splitlines():
        mark = line.strip()
        if fence:
            if mark.startswith(fence) and not mark.strip(fence[0]):
                fence = ""
        elif match := re.match(r"`{3,}|~{3,}", mark):
            fence = match[0]
        else:
            lines.append(line.rstrip())
    return re.sub(r"<!--.*?(?:-->|\Z)", lambda m: m[0] if m[0] in keep else "",
                  "\n".join(lines), flags=re.S)


def check_tracker(root, markers, issues, warnings):
    # StructuralView は直下のみ一覧に掲載し、下位の Issue は親から参照する。
    parents = {}
    for n, body in issues.items():
        if n == root:
            continue
        links = (re.findall(rf"^Parent #{NUMBER}$", body, re.M)
                 if root == TRACKERS["StructuralView"][0] else [root])
        if len(links) != 1 or int(links[0]) not in issues:
            warnings.append(f"#{n} Parent に未完了の親 Issue を1件指定してください")
            continue
        parent = parents[n] = int(links[0])
        if parent != root and not re.search(
                rf"(?:(?<![\w/.-])#|https://github\.com/Immutive/StructuralView/issues/){n}\b",
                issues[parent]):
            warnings.append(f"親 #{parent} から #{n} への参照がありません")

    checked = set()
    for start in parents:
        n, seen = start, set()
        while n in parents and n not in checked:
            if n in seen:
                warnings.append(f"#{n} Parent が循環しています")
                break
            seen.add(n)
            n = parents[n]
        checked.update(seen)

    begin, end = markers
    raw = issues[root]
    if raw.count(begin) != 1 or raw.count(end) != 1 or raw.index(begin) >= raw.index(end):
        warnings.append(f"#{root} 進行中一覧の開始・終了マーカーを1組指定してください")
        return
    section = raw.partition(begin)[2].partition(end)[0]
    listed = Counter(map(int, re.findall(rf"^- #{NUMBER} +\S", section, re.M)))
    expected = {n for n, parent in parents.items() if parent == root}
    for n, count in listed.items():
        if count > 1:
            warnings.append(f"#{root} の一覧で #{n} が重複しています")
        if n not in expected:
            warnings.append(f"#{root} の一覧の #{n} は未完了の直下の Issue ではありません")
    for n in sorted(expected - listed.keys()):
        warnings.append(f"#{n} が #{root} の進行中一覧にありません")


def audit(repo, rows, milestones, today: date) -> list[str]:
    """全ページ取得後の GitHub REST 応答を検査し、固定文と番号だけを返す。"""
    root, tag = TRACKERS[repo]
    markers = (f"<!-- {tag} -->", f"<!-- /{tag} -->")
    for batch in (rows, milestones):
        ids = {r["number"] for r in batch}
        if len(ids) != len(batch) or not all(type(i) is int and i > 0 for i in ids):
            return ["取得した番号に重複または不正な値があります。全ページを再取得してください"]
    warnings = []
    active = set()
    for ms in milestones:
        if ms["state"] == "open":
            number = ms["number"]
            active.add(number)
            if ms.get("due_on") and date.fromisoformat(ms["due_on"][:10]) < today:
                warnings.append(f"マイルストーン {number} は期限を過ぎています")

    opened = sorted((r for r in rows if r["state"] == "open"), key=lambda r: r["number"])
    issues = {r["number"]: prose(r["body"], markers) for r in opened if "pull_request" not in r}
    if root not in issues:
        warnings.append(f"進捗管理 Issue #{root} が未完了一覧にありません")
    for row in opened:
        n = row["number"]
        ms = (row.get("milestone") or {}).get("number")
        if ms is not None and type(ms) is not int:
            warnings.append(f"#{n} マイルストーン番号を確認できません")
        elif ms is not None and ms not in active:
            warnings.append(f"#{n} マイルストーン {ms} は終了済みか未取得です")
        if "pull_request" in row:
            body = prose(row["body"])
            links = re.findall(rf"^(?:Refs|Closes) #{NUMBER}(?= |$)", body, re.M)
            closing = set(map(int, re.findall(rf"^Closes #{NUMBER}(?= |$)", body, re.M)))
            for target in sorted(closing & issues.keys()):
                if next_step(issues[target]) == "decision":
                    warnings.append(f"PR #{n} は判断待ちの #{target} を終了対象にしています。"
                                    "決定を記録して Next を更新するか、独立作業には Refs を使ってください")
            if not links:
                warnings.append(f"PR #{n} に追跡先 Refs #番号 または Closes #番号 が必要です")
            for target in sorted(set(map(int, links)) - issues.keys()):
                warnings.append(f"PR #{n} の追跡先 #{target} が未完了 Issue にありません")
            continue
        if n == root:
            check_tracker(root, markers, issues, warnings)
            if repo == "ValueCollections":
                continue
        if repo == "StructuralView" and ms is None:
            warnings.append(f"#{n} マイルストーンが未設定です")
        step = next_step(issues[n])
        if not step:
            warnings.append(f"#{n} Next に状態と次の作業を1件指定してください")
        elif step == "hold" and len(re.findall(r"^Revisit +\S", issues[n], re.M)) != 1:
            warnings.append(f"#{n} 保留の再検討条件 Revisit が必要です")
    return warnings


def progress(repo, rows, milestones):
    """既存の割当と次の作業から集計する。担当者や対象版は推定しない。"""
    base = f"https://github.com/Immutive/{repo}"
    groups = {int(m["number"]): {} for m in milestones if m["state"] == "open"}
    for row in sorted(rows, key=lambda r: r["number"]):
        if "pull_request" in row or row["state"] != "open":
            continue
        n = int(row["number"])
        milestone = (row.get("milestone") or {}).get("number")
        group = groups.setdefault(milestone if type(milestone) is int else 0, {})
        kind = NEXT.get(next_step(prose(row["body"])), "要確認")
        if n == TRACKERS[repo][0]:
            kind = "進捗一覧"
        group.setdefault(kind, []).append(n)
    result = []
    for number, states in sorted(groups.items()):
        link = (f"[マイルストーン {number}]({base}/milestone/{number})" if number else "マイルストーン未設定")
        parts = []
        for name, ids in states.items():
            links = " ".join(f"[#{i}]({base}/issues/{i})" for i in ids[:8])
            more = f" ほか{len(ids)-8}件" if len(ids) > 8 else ""
            parts.append(f"{name} {links}{more}")
        result.append(f"{repo} ・ {link}　" + (" ／ ".join(parts) or "未完了 Issue 0 件"))
    return result
