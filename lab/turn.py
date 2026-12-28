#!/usr/bin/env python3
"""Whose turn is it, and what is known? The first command of an automatic improvement run (IMPROVE.md). Reads GitHub, changes nothing.

python3 -m lab.turn"""
import datetime
import glob
import json
import os
import shutil
import subprocess
import tempfile

from . import note, plan

DAYS = 6
QUIET_HOURS = 12  # a branch with younger, unmerged work belongs to a session that may still be going


def at_work(branches, main="main"):
    """[(name, hours since its last commit)] of the unmerged branches with fresh work. branches: [(name, hours, merged)]"""
    return [(n, h) for n, h, merged in branches if n != main and not merged and h < QUIET_HOURS and not n.startswith("claude/improve-")]  # those are the runs' own; the notebook keeps two apart


def branches(repo):
    d = tempfile.mkdtemp()
    try:
        subprocess.run(["git", "init", "-q", "--bare", d], check=True)
        head = subprocess.run(["git", "ls-remote", "--symref", "https://github.com/" + repo, "HEAD"], capture_output=True, text=True, check=True).stdout.split()[1].split("/")[-1]
        subprocess.run(["git", "-C", d, "fetch", "-q", "--filter=tree:0", "--no-tags", "https://github.com/" + repo, "+refs/heads/*:refs/heads/*"], check=True, timeout=300)
        out = subprocess.run(["git", "-C", d, "for-each-ref", "--sort=-committerdate", "--format=%(refname:short) %(committerdate:unix)", "refs/heads"], capture_output=True, text=True, check=True).stdout
        t = datetime.datetime.now().timestamp()
        got = []
        for line in out.splitlines()[:40]:
            n, at = line.rsplit(" ", 1)
            merged = subprocess.run(["git", "-C", d, "merge-base", "--is-ancestor", n, head], capture_output=True).returncode == 0
            got.append((n, (t - int(at)) / 3600, merged))
        return got, head
    finally:
        shutil.rmtree(d, ignore_errors=True)


def order(apps, now=None):
    """Apps that may have their turn, the most urgent first. apps: {name: {"red": time of a confirmed fault or "", "last": time of its last automatic run or "", "busy": bool, "open": is there unfinished work of the last run}}
    One run a week for each app; a fault goes first only while it is news to the app's last run, so that one app with a fault nobody can repair
    doesn't keep the others waiting."""
    def news(x):
        return x["red"] > x["last"]
    free = [n for n, x in apps.items() if not x["busy"] and (not x["last"] or note.age_hours(x["last"], now) >= DAYS * 24 or news(x) or x.get("open"))]
    return sorted(free, key=lambda n: (not news(apps[n]), not apps[n].get("open"), apps[n]["last"], n))


def main():
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    os.chdir(here)
    d = tempfile.mkdtemp()
    try:
        url = subprocess.run(["git", "remote", "get-url", "origin"], capture_output=True, text=True, check=True).stdout.strip()
        subprocess.run(["git", "clone", "-q", "--depth", "1", "--branch", "results", "--filter=blob:none", "--sparse", url, d], check=True)
        subprocess.run(["git", "-C", d, "sparse-checkout", "set", "results"], check=True)
        book = note.EMPTY
        if os.path.exists(os.path.join(d, note.FILE)):
            with open(os.path.join(d, note.FILE), encoding="utf-8") as f:
                book = json.load(f)
        apps = {}
        for path in sorted(glob.glob("recipes/*.json")):
            with open(path, encoding="utf-8") as f:
                r = json.load(f)
            if r["app"] not in note.APPS:
                continue
            tested = sorted((os.path.basename(x) for x in glob.glob(os.path.join(d, "results", r["app"], "*"))), key=plan.version_key)
            try:
                newest = plan.versions(r, plan.releases(r["repo"]))[:1]
            except OSError as e:  # urllib's HTTPError too: a session may reach a repository's releases only once it is attached
                newest = []
                print("%s: its releases could not be read here (%s); attach %s and run this again" % (r["app"], e, r["repo"]))
            found = [x for role in r["roles"] for x in plan.stored(d, r["app"], role, tested[-1])] if tested else []
            b, main_branch = branches(r["repo"])
            busy = at_work(b, main_branch)
            last = max([x["at"] for x in book["log"] if x["app"] == r["app"]], default="")
            red = max([x.get("at", "") for x in found if x["status"] == "red" and x.get("confirmed")], default="")
            left = note.unfinished(book["log"], r["app"])
            apps[r["app"]] = {"red": red, "last": last, "busy": bool(busy), "open": bool(left)}
            print("%s (%s)\n  newest release %s (its code: tag %s), default branch %s, newest tested %s, last automatic run %s" % (r["app"], r["repo"], newest[0] if newest else "?", r.get("tag", "v{version}").format(version=newest[0]) if newest else "?", main_branch, tested[-1] if tested else "none", last or "never"))
            for x in found:
                for y in x["reasons"]:
                    print("  %s%s: %s" % (y["level"], " (confirmed)" if y["level"] == "red" and x.get("confirmed") else "", y["text"][:250]))
            if newest and tested and newest[0] != tested[-1]:
                print("  the newest release has no test yet: go on, and look at its result before you release anything")
            if left:
                print("  UNFINISHED on branch %s: %s" % (left["branch"], left["says"]))
            areas = ["%s (%s)" % (x["area"], x["at"][:10]) for x in book["log"] if x["app"] == r["app"] and x.get("area")]
            if areas:
                print("  areas looked at: " + ", ".join(areas[-12:]))
            for n, h in busy:
                print("  AT WORK: branch %s, last commit %.0f h ago, not merged" % (n, h))
        if note.stopped(here):
            print("\nSTOP: the file improve/STOP is there. No automatic run.")
            return
        run = book["running"]
        if run:
            print("\nRUNNING: %s since %s, last word %s (%.1f h ago): %s, branch %s" % (run["app"], run["since"], run["last"], note.age_hours(run["last"]), run["step"], run["branch"] or "none"))
        turn = order(apps)
        print("\nTURN: " + (", then ".join(turn) if turn else "nobody: every app had its run in the last %d days, or a session is at work in it" % DAYS))
    finally:
        shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    main()
