#!/usr/bin/env python3
"""Decides what to test tonight: the newest release of each app, once (RULES.md). Prints the list for GitHub Actions.

python3 -m lab.plan --results DIR [--app LinkMeter --old 0.2.339 --new 0.2.343 --role phone --copies 3]
DIR is a copy of the branch "results".

A new version is tested with the app's default settings first. When there is nothing new for an app, one of its settings profiles that the newest version has not
had yet takes its turn, one a night for each app (RULES.md)."""
import argparse
import glob
import hashlib
import json
import os
import re
import sys
import urllib.request

from . import profiles

GREY_TRIES = 3
VERSION = re.compile(r"[0-9A-Za-z][0-9A-Za-z.\-]{0,40}")
BRANCH = re.compile(r"[0-9A-Za-z][0-9A-Za-z._/-]{0,100}")


def version_key(v):
    return [int(x) for x in re.findall(r"\d+", v)]


def releases(repo):
    """Version names of a repository's finished releases, newest first."""
    req = urllib.request.Request("https://api.github.com/repos/%s/releases?per_page=30" % repo, headers={"Accept": "application/vnd.github+json"})
    token = os.environ.get("GH_TOKEN")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req, timeout=60) as r:
        got = json.load(r)
    return [x for x in got if not x["draft"]]


def versions(recipe, got):
    """[version] that have this app's file, newest first."""
    out = []
    first, last = recipe.get("tag", "v{version}").split("{version}")
    for x in got:
        t = x["tag_name"]
        if x.get("prerelease") and not recipe.get("prereleases") or not (t.startswith(first) and t.endswith(last)):
            continue
        v = t[len(first):len(t) - len(last)]
        if VERSION.fullmatch(v) and recipe["file"].format(version=v) in {a["name"] for a in x["assets"]}:
            out.append(v)
    return sorted(set(out), key=version_key, reverse=True)


def recipe_hash(path):
    """Changes when the recipe or a stand-in changes: a test that was out of date is then tried again."""
    h = hashlib.sha256()
    for p in [path] + sorted(glob.glob("partners/src/lab/*.java")) + sorted(glob.glob("partners/*.json") + ["lab/steps.py"]):
        with open(p, "rb") as f:
            h.update(f.read())
    return h.hexdigest()[:12]


def stored(results, app, role, version):
    out = []
    for p in sorted(glob.glob(os.path.join(results, "results", app, version, role + ".*.json"))):
        try:
            with open(p, encoding="utf-8") as f:
                out.append(json.load(f))
        except (OSError, ValueError):
            continue
    return out


def due(done, recipe_id):
    """Is a test of this version still wanted, given the results stored for it?"""
    if any(r["status"] != "grey" for r in done):
        return False
    return sum(1 for r in done if r.get("recipe") == recipe_id) < GREY_TRIES


def of(profile, done):
    return [r for r in done if r.get("profile", "default") == profile]


def last_good(results, app, role, before, profile="default"):
    """The newest stored result of an older version that is not grey, with the same settings: what this one is compared with."""
    best = None
    for d in glob.glob(os.path.join(results, "results", app, "*")):
        v = os.path.basename(d)
        if version_key(v) >= version_key(before):
            continue
        for r in of(profile, stored(results, app, role, v)):
            if r["status"] != "grey" and (best is None or version_key(v) > version_key(best["new"])):
                best = r
    return best


def tonight(results, only=None, got=None):
    out = []
    for path in sorted(glob.glob("recipes/*.json")):
        with open(path, encoding="utf-8") as f:
            r = json.load(f)
        if only and r["app"].lower() != only.lower():
            continue
        vs = versions(r, (got or releases)(r["repo"]))
        if len(vs) < 2:
            continue
        rid = recipe_hash(path)
        mine = []
        for role, part in r["roles"].items():
            if due(of("default", stored(results, r["app"], role, vs[0])), rid):
                mine.append(item(r, path, role, part, vs[1], vs[0], 1))
        out += mine or one_profile(results, r, path, rid, vs)
    return out


def one_profile(results, r, path, rid, vs):
    todo = [(k, role, part) for role, part in r["roles"].items()
            for k, name in enumerate(profiles.table(part.get("switches", {}).get("on_off", {}))) if name != "default"]
    for k, role, part in sorted(todo, key=lambda x: (x[0], x[1])):
        name = list(profiles.table(part["switches"]["on_off"]))[k]
        if due(of(name, stored(results, r["app"], role, vs[0])), rid):
            return [item(r, path, role, part, vs[1], vs[0], 1, name)]
    return []


def item(r, path, role, part, old, new, n, profile="default", branch=""):
    return {"profile": profile, "branch": branch, "app": r["app"], "recipe": path, "repo": r["repo"], "file": r["file"], "tag": r.get("tag", "v{version}"), "role": role, "device": part["device"], "old": old, "new": new,
            "n": n, "id": "%s-%s-%s%s-%d" % (r["app"], role, new, "" if profile == "default" else "-" + profile, n)}


def by_hand(a):
    for path in sorted(glob.glob("recipes/*.json")):
        with open(path, encoding="utf-8") as f:
            r = json.load(f)
        if r["app"].lower() == a.app.lower():
            break
    else:
        sys.exit("no recipe for " + a.app)
    roles = [a.role] if a.role else list(r["roles"])
    return [item(r, path, role, r["roles"][role], a.old, a.new, n + 1, a.profile or "default", a.branch) for role in roles for n in range(a.copies)]


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--results", required=True)
    for x in ("app", "old", "new", "role", "profile", "branch"):
        p.add_argument("--" + x, default="")
    p.add_argument("--copies", type=int, default=1)
    a = p.parse_args(argv)
    if a.new and not (a.app and a.old):
        sys.exit("a test by hand needs the app, the old and the new version")
    if a.branch and not (a.new and BRANCH.fullmatch(a.branch)):
        sys.exit("a test of a branch needs its name and a name for the version (new)")
    if a.profile and not re.fullmatch(r"[a-z0-9-]{1,20}", a.profile):
        sys.exit("odd profile")
    for v in (a.old, a.new):
        if v and not VERSION.fullmatch(v):
            sys.exit("odd version " + v)
    todo = by_hand(a) if a.new else tonight(a.results, a.app or None)
    build = {}
    if a.branch:
        with open(todo[0]["recipe"], encoding="utf-8") as f:
            build = json.load(f).get("build") or sys.exit("this recipe does not say how the app is built")
        build = dict(build, repo=todo[0]["repo"], branch=a.branch)
    line = "todo=" + json.dumps(todo) + "\nbuild=" + json.dumps(build)
    print(line)
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(line + "\n" + "count=%d\n" % len(todo))


if __name__ == "__main__":
    main()
