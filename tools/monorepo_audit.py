"""Use the same tracker after both products adopt the monorepo."""
import argparse
from datetime import datetime, timezone
import os
from pathlib import Path
import audit
import cycle
import monorepo as adoption

ROOT = "repos/Immutive/Immutive/"
LINK = "https://github.com/Immutive/Immutive"


def report(plan, api):
    head = plan["base"]
    adoption.require(api(ROOT+"commits/main")["sha"] == head, "Recheck destination main")
    branches = api(ROOT+"pulls?state=open&base=main&per_page=100", pages=True)
    updates = [p for p in branches if (p["head"].get("repo") or {}).get("full_name") ==
               "Immutive/Immutive" and p["head"]["ref"].startswith("automation/adopt-")]
    changes = sorted(plan["files"])
    state = "一致" if not changes else f"未反映 {len(changes)}ファイル"
    rows = [f"### 共通開発方針 {plan['edition']} ・ [モノレポ]({LINK}/commit/{head})",
            "", f"4製品の適用状況　{state}",
            f"方針 {plan['sha'][:12]} ・ 開発手順 {plan['skill'][:12]} ・ 品質 {plan['quality'][:12]}",
            f"[未完了作業]({LINK}/issues) ・ [切替の記録]({LINK}/issues/3)"]
    if changes:
        rows.append("対象　" + "、".join(f"`{path}`" for path in changes))
    for p in updates:
        label = "対象の改訂" if p["head"]["ref"] == plan["branch"] else "別の改訂"
        rows.append(f"- [{label} の更新 PR]({LINK}/pull/{int(p['number'])})")
    if len(updates) > 1 or updates and not changes:
        rows.append("開いている更新 PR と適用済みの差分を照合する。重複提案は保留。")
    rows.append(f"監査日時　{datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC")
    return "\n".join(rows), bool(changes or updates)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("checkout", type=Path)
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    if args.publish:
        adoption.require(os.getenv("IMMUTIVE_POLICY_TARGET") == "monorepo" and
                         os.getenv("GITHUB_REPOSITORY") == "Immutive/.github" and
                         os.getenv("GITHUB_REF") == "refs/heads/main" and
                         os.getenv("GITHUB_EVENT_NAME") in ("push", "schedule", "workflow_dispatch", "issue_comment"),
                         "Use the approved tracker only on the active policy branch")
    plan = adoption.reconcile(*adoption.checkout(args.checkout))
    text, pending = report(plan, audit.api)
    text += "\n\n" + cycle.weekly(audit.api, {"Immutive": (3, "products.yml")})
    print(text)
    if args.publish:
        adoption.require(audit.api(ROOT+"commits/main")["sha"] == plan["base"], "Stale audit")
        source = adoption.propose.git(adoption.propose.ROOT, "rev-parse", "HEAD").strip()
        adoption.require(audit.api("repos/Immutive/.github/commits/main")["sha"] == source,
                         "Stale policy")
        audit.publish(text)
    return int(pending)


if __name__ == "__main__":
    raise SystemExit(main())
