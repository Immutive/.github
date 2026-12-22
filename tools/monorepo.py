"""Prepare one reviewed update for the monorepo, without changing the active two-repo flow."""
import argparse
import json
from pathlib import Path
import re
import subprocess

import propose
import quality
import submit
from audit import SKILL
from process import prose

TARGET = "Immutive"
PREFIXES = ("", "products/StructuralView/", "products/ValueCollections/")
PRODUCTS = ("structuralview", "invariants", "valuecollections", "immutability")
INDEX = "eng/provenance.json"
SKILL_LABEL = "[共通開発手順]("


def require(value, message):
    if not value:
        raise ValueError(message)


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "Duplicate JSON key")
    return obj


def skill_history():
    root = propose.ROOT
    require(quality._git(root, "rev-parse", "--is-shallow-repository").strip() == "false",
            "Full history required to verify the shared development procedure")
    history = quality._git(root, "log", "--first-parent", "--format=%H", "HEAD", "--", SKILL).splitlines()
    require(history and all(re.fullmatch(propose.SHA, c) for c in history), "Invalid skill history")
    return history


def skill_link(sha):
    return f"{SKILL_LABEL}{propose.BLOB}{sha}/{SKILL})"


def skill_updates(docs):
    history = skill_history()
    latest = history[0]
    pattern = r"^" + re.escape(SKILL_LABEL + propose.BLOB) + f"({propose.SHA})/" + re.escape(SKILL + ")")
    pins = set()
    for prefix in PREFIXES[1:]:
        text = docs[prefix + propose.AGENTS]
        pin = re.search(pattern, prose(text), re.M)
        require(pin and text.count(SKILL_LABEL) == 1 and pin[1] in history,
                f"Expected one first-parent development procedure pin in {prefix}")
        pins.add(pin[1])
    require(len(pins) == 1, "Mixed development procedure pins")
    previous, = pins
    copies = {}
    for sha in {latest, previous}:
        entry = quality._git(propose.ROOT, "ls-tree", sha, "--", SKILL)
        require(entry.startswith("100644 blob "), "Expected regular development procedure source")
        copies[sha] = quality._git(propose.ROOT, "cat-file", "blob", sha + ":" + SKILL)
    changes = {}
    for prefix in PREFIXES[1:]:
        path = prefix + SKILL
        require(docs[path] == copies[previous], f"Local development procedure differs in {prefix}")
        if copies[previous] != copies[latest]:
            changes[path] = copies[latest]
        if previous != latest:
            agents = prefix + propose.AGENTS
            changes[agents] = propose.replace_once(docs[agents], skill_link(previous), skill_link(latest))
    return latest, changes


def checkout(root):
    """Read regular blobs at the exact base, never run downstream code."""
    def git(*args):
        return subprocess.check_output(["git", "--no-replace-objects", "-C", str(root), *args]).decode()
    base = git("rev-parse", "HEAD").strip()
    require(re.fullmatch("[0-9a-f]{64}", base), "Unexpected monorepo commit")
    names = [INDEX, "eng/products.json"]
    for prefix in PREFIXES:
        names.extend(prefix + name for name in propose.FILES)
        if prefix:
            names.append(prefix + SKILL)
            names.extend(prefix + name for name in quality.PATHS)
    entries = git("ls-tree", base, "--", *names).splitlines()
    require(len(entries) == len(names) and all(e.startswith("100644 blob ") for e in entries),
            "Missing or non-regular controlled files")
    docs = {n: git("cat-file", "blob", base + ":" + n) for n in names}
    require(set(json.loads(docs.pop("eng/products.json"), object_pairs_hook=unique)["products"]) ==
            set(PRODUCTS), "Review the affected product list")
    return base, docs


def reconcile(base, docs):
    hist = propose.history()
    edition = next(reversed(hist))
    sha = hist[edition]
    target = quality.revision(propose.ROOT)
    metadata = json.loads(docs[INDEX], object_pairs_hook=unique)
    source = metadata["policy"]
    previous = f"第{source['edition']}版"
    require(source["commit"] == hist.get(previous), "Policy pin is not on first-parent history")
    old = f"{propose.LABEL}{previous}]({propose.BLOB}{source['commit']}/{propose.POLICY})"
    new = f"{propose.LABEL}{edition}]({propose.BLOB}{sha}/{propose.POLICY})"
    skill, changes = skill_updates(docs)
    for prefix in PREFIXES:
        for name in propose.FILES:
            path = prefix + name
            value = changes.get(path, docs[path])
            require(value.count(propose.LABEL) == 1 and value.count(old) == 1, "Mixed policy pins")
            if old != new:
                changes[path] = value.replace(old, new)
        if prefix:
            files = {k: docs[prefix + k] for k in quality.PATHS}
            require(json.loads(files[quality.PATHS[-1]], object_pairs_hook=unique) == source["quality"],
                    "Mixed quality pins")
            for name, text in quality.propose(propose.ROOT, files, target).items():
                changes[prefix + name] = text
    if old != new or source["quality"]["commit"] != target:
        metadata["policy"].update(
            edition=propose.edition_number(edition), commit=sha,
            quality=json.loads(quality.snapshot(propose.ROOT, target)[quality.PATHS[-1]]))
        changes[INDEX] = json.dumps(metadata, ensure_ascii=False, indent=2) + "\n"
    return dict(base=base, sha=sha, quality=target, skill=skill, edition=edition, files=changes,
                branch=f"automation/adopt-{sha[:12]}-{target[:12]}-{skill[:12]}")


def review(plan, assessment):
    for key in ("base", "sha", "quality", "skill"):
        require(assessment.get(key) == plan[key], "Stale assessment")
    require(bool(plan["files"]), "No changes to submit")
    require(set(assessment["products"]) == set(PRODUCTS), "Assess all four products")
    body = ["Refs #3", "Policy " + plan["sha"], "Quality " + plan["quality"], "Skill " + plan["skill"]]
    for key, name in submit.FIELDS.items():
        body.append(name + " " + submit.validate_field(key, assessment.get(key)))
    for key in PRODUCTS:
        body.append("- " + key + "　" + submit.validate_field(key, assessment["products"][key]))
    return dict(plan, title="4製品で共通方針・開発手順・品質報告の採用版を揃える", body="\n".join(body), draft=True)


def submit_after_switch(root, assessment):
    # Independent of user-editable plan JSON. Both main heads and duplicates are
    # checked again by submit.submit. Allow only a new draft on the adopted base.
    base, docs = checkout(root)
    updated = review(reconcile(base, docs), assessment)
    require(submit.gh("repos/Immutive/Immutive/commits/main")["sha"] == base, "Not adopted on main")
    active = submit.gh("repos/Immutive/Immutive/pulls?state=open&base=main&per_page=100")
    require(len(active) < 100 and not any(
        (p["head"].get("repo") or {}).get("full_name") == "Immutive/Immutive"
        and p["head"]["ref"].startswith("automation/adopt-") for p in active),
        "Reconcile open adoption PRs or incomplete pagination before submitting")
    return submit.submit(TARGET, updated)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("checkout", type=Path)
    cli.add_argument("--review", type=Path)
    cli.add_argument("--apply", action="store_true")
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    if args.apply and (args.check or not args.review):
        cli.error("Application requires reviewed data, separate from audit")
    plan = reconcile(*checkout(args.checkout))
    if args.review:
        assessment = json.loads(args.review.read_bytes(), object_pairs_hook=unique)
        plan = submit_after_switch(args.checkout, assessment) if args.apply else review(plan, assessment)
    if args.check:
        plan["files"] = sorted(plan["files"])
    print(json.dumps(plan, ensure_ascii=False, indent=2))
    if args.check and plan["files"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
