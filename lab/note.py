#!/usr/bin/env python3
"""The notebook of the automatic improvement runs (IMPROVE.md): the file improve.json on the branch "results". The owner's page shows it.
Everything in it is public: no private report, no site name, nothing about the owner.

python3 -m lab.note show
python3 -m lab.note start --app Kestrel                          takes the run; refuses while another one is at work
python3 -m lab.note step  --says "..." [--branch claude/x]       where the run stands, after every finished step
python3 -m lab.note idea  --app Swoop --says "..." --why "..."   listed for the owner, never built by itself
python3 -m lab.note done  --app Kestrel --did released --version V --says "what got better" --shown "how that was shown" --look "what still needs a look" --undo "how"
python3 -m lab.note done  --app Kestrel --did nothing --area "start" --says "what was looked at, and why nothing was worth it"
python3 -m lab.note done  --app Kestrel --did stopped --says "what is ready, what is missing"      its branch stays; the next run finishes it
(--area: the part of the code that was looked at, for a lead from section 2, point 6)
python3 -m lab.note undone --app Kestrel --version V --says "why"   an automatic update was taken back; this also closes the run
The file improve/STOP on the branch main stops every new run."""
import argparse
import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile

APPS = ("Kestrel", "Swoop", "yt-lite", "LinkMeter")
CARRIED = 2  # so often may a cut-off run be carried on; after that it is closed, or one app would keep the others waiting for good
HOURS = 4  # a run that wrote nothing for this long was cut off: the next session carries on with it
FILE = "improve.json"
EMPTY = {"v": 1, "running": None, "log": [], "ideas": []}


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def age_hours(at, t=None):
    a, b = (datetime.datetime.strptime(x, "%Y-%m-%dT%H:%M:%SZ") for x in (at, t or now()))
    return (b - a).total_seconds() / 3600


def text(s, most=400):
    s = "".join(c if c.isprintable() else " " for c in s or "").strip()
    if len(s) > most:
        raise SystemExit("too long (%d letters, at most %d): %s..." % (len(s), most, s[:60]))
    return s


def change(d, a, t):
    """The notebook after one command. Raises SystemExit when the command is not allowed now."""
    run = d["running"]
    if a.what == "start":
        if run and age_hours(run["last"], t) < HOURS:
            raise SystemExit("STOP: a run for %s is at work (last word %s: %s). Never two at once." % (run["app"], run["last"], run["step"]))
        if run and run["app"] != a.app:
            raise SystemExit("A run for %s was cut off (%s, branch %s). Finish that one first: start --app %s" % (run["app"], run["step"], run["branch"] or "none", run["app"]))
        if run and run.get("carried", 0) >= CARRIED:
            raise SystemExit("This run was cut off %d times. Close it: done --app %s --did stopped --says \"what is missing\" (its branch %s stays), then take the next turn."
                             % (run["carried"] + 1, run["app"], run["branch"] or "none"))
        if run:
            run["last"] = t
            run["carried"] = run.get("carried", 0) + 1
            print("CARRY ON: %s, branch %s, last step: %s" % (run["app"], run["branch"] or "none", run["step"]))
        else:
            d["running"] = {"app": a.app, "since": t, "last": t, "branch": "", "step": "started"}
    elif a.what == "step":
        if not run:
            raise SystemExit("no run was started")
        run["last"], run["step"] = t, text(a.says)
        if a.branch:
            run["branch"] = text(a.branch, 100)
    elif a.what == "idea":
        if any(x["app"] == a.app and x["says"] == a.says for x in d["ideas"]):
            raise SystemExit("this idea is in the list already")
        d["ideas"].append({"at": t, "app": a.app, "says": text(a.says), "why": text(a.why)})
    elif a.what == "done":
        if not run or run["app"] != a.app:
            raise SystemExit("no run for %s was started" % a.app)
        if a.did == "released" and not all((a.version, a.says, a.shown, a.look, a.undo)):
            raise SystemExit("a released update needs --version --says --shown --look --undo")
        d["log"].append({"at": t, "app": a.app, "did": a.did, "version": text(a.version, 60), "says": text(a.says), "shown": text(a.shown), "look": text(a.look), "undo": text(a.undo), "branch": run["branch"], "area": text(a.area, 60)})
        d["running"] = None
    elif a.what == "undone":
        hit = [x for x in d["log"] if x["app"] == a.app and x["version"] == a.version and x["did"] == "released"]
        if not hit:
            raise SystemExit("no automatic update %s %s" % (a.app, a.version))
        hit[-1]["undone"] = {"at": t, "says": text(a.says)}
        if run and run["app"] == a.app:
            d["running"] = None
    return d


def unfinished(log, app):
    """The entry of the app's last run when that stopped with work on a branch. Stopped twice in a row: nobody can finish it, so it no longer goes first."""
    mine = [x for x in log if x["app"] == app]
    if mine and mine[-1]["did"] == "stopped" and mine[-1].get("branch") and not (len(mine) > 1 and mine[-2]["did"] == "stopped"):
        return mine[-1]
    return None


def stopped(here):
    """Is the brake on? The file improve/STOP on the branch main (or in this copy)."""
    if os.path.exists(os.path.join(here, "improve", "STOP")):
        return True
    git(here, "fetch", "-q", "origin", "main", check=False)
    return git(here, "cat-file", "-e", "origin/main:improve/STOP", check=False).returncode == 0


def git(d, *args, check=True):
    r = subprocess.run(["git", "-C", d] + list(args), capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError("git %s: %s" % (args[0], r.stderr.strip()[-300:]))
    return r


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("what", choices=["show", "start", "step", "idea", "done", "undone"])
    p.add_argument("--app", choices=APPS)
    p.add_argument("--did", choices=["released", "nothing", "stopped"])
    for x in ("says", "why", "version", "shown", "look", "undo", "branch", "area"):
        p.add_argument("--" + x, default="")
    a = p.parse_args(argv)
    if a.what in ("start", "idea", "done", "undone") and not a.app or a.what == "done" and not a.did or a.what in ("step", "idea", "done", "undone") and not a.says:
        p.error("something is missing for \"%s\"" % a.what)
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if a.what == "start" and stopped(here):
        sys.exit("STOP: the file improve/STOP is there. No automatic run until it is gone.")
    url = os.environ.get("LAB_REMOTE") or git(here, "remote", "get-url", "origin").stdout.strip()
    for n in range(4):
        d = tempfile.mkdtemp()
        try:
            subprocess.run(["git", "clone", "-q", "--depth", "1", "--branch", "results", "--filter=blob:none", "--sparse", url, d], check=True, capture_output=True)
            f = os.path.join(d, FILE)
            book = dict(EMPTY, log=[], ideas=[])
            if os.path.exists(f):
                with open(f, encoding="utf-8") as h:
                    book = json.load(h)
            if a.what == "show":
                print(json.dumps(book, indent=1, ensure_ascii=False))
                return
            book = change(book, a, now())
            with open(f, "w", encoding="utf-8") as h:
                json.dump(book, h, indent=1, ensure_ascii=False)
                h.write("\n")
            git(d, "add", FILE)
            git(d, "-c", "user.name=Claude", "-c", "user.email=noreply@anthropic.com", "commit", "-q", "-m", "improve: %s %s" % (a.what, a.app or ""))
            if git(d, "push", "-q", "origin", "HEAD:results", check=False).returncode == 0:
                print("noted: %s %s" % (a.what, a.app or ""))
                return
        finally:
            shutil.rmtree(d, ignore_errors=True)
    sys.exit("could not save the note: the branch \"results\" kept changing")


if __name__ == "__main__":
    main()
