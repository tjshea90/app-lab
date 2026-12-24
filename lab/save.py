#!/usr/bin/env python3
"""After the tests: `again` names the tests that found something red (they run once more, on a fresh machine), `save` writes what is kept on the branch
"results": one small file for each test and last-run.json, every night, tested or not.

python3 -m lab.save again --todo JSON --got DIR
python3 -m lab.save save --todo JSON --got DIR --results DIR --mode nightly|byhand"""
import argparse
import glob
import json
import os
import re
import time

from . import judge, plan


def result(got, t):
    """The result file of one test, or a grey one that says the device never came up."""
    p = os.path.join(got, "result-" + t["id"], "result.json")
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"v": 1, "app": t["app"], "role": t["role"], "old": t["old"], "new": t["new"], "profile": t.get("profile", "default"), "status": "grey", "watches": [],
                "events": {}, "starts": {}, "device": {"kind": t["device"]}, "seconds": 0, "run": os.environ.get("GITHUB_RUN_ID", ""),
                "lab": os.environ.get("GITHUB_SHA", "")[:12], "at": now(),
                "reasons": [judge.reason("grey", "device", "Device failed: the simulated device did not start, or the test was cut off.")]}


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def second(t):
    return dict(t, n=t["n"] + 1, id=re.sub(r"\d+$", str(t["n"] + 1), t["id"]))


def again(todo, got):
    return [second(t) for t in todo if result(got, t)["status"] == "red"]


def write(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, sort_keys=True)
        f.write("\n")


def save(todo, got, results, mode, trouble=()):
    kept = []
    for t in todo:
        first = result(got, t)
        first["recipe"] = plan.recipe_hash(t["recipe"])
        if mode == "byhand":
            # every run is its own file: nothing is merged, nothing here steers the nightly run
            write(os.path.join(results, "byhand", first.get("run") or "local", t["id"] + ".json"), first)
            kept.append(first)
            continue
        two = result(got, second(t)) if first["status"] == "red" else None
        res = judge.confirm(first, two)
        d = os.path.join(results, "results", t["app"], t["new"])
        n = 1 + max([int(m.group(1)) for p in glob.glob(os.path.join(d, t["role"] + ".*.json")) if (m := re.search(r"\.(\d+)\.json$", p))] or [0])
        write(os.path.join(d, "%s.%d.json" % (t["role"], n)), res)
        kept.append(res)
    if mode == "nightly":
        write(os.path.join(results, "last-run.json"), {"v": 1, "at": now(), "run": os.environ.get("GITHUB_RUN_ID", ""), "lab": os.environ.get("GITHUB_SHA", "")[:12],
              "trouble": list(trouble), "tested": [{"app": r["app"], "role": r["role"], "new": r["new"], "profile": r.get("profile", "default"), "status": r["status"], "confirmed": r.get("confirmed", False)} for r in kept]})
    return kept


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("what", choices=["again", "save"])
    p.add_argument("--todo", required=True)
    p.add_argument("--got", required=True)
    p.add_argument("--trouble", default="[]")
    p.add_argument("--results")
    p.add_argument("--mode", choices=["nightly", "byhand"], default="nightly")
    a = p.parse_args(argv)
    todo = json.loads(a.todo or "[]")
    if a.what == "again":
        more = again(todo, a.got)
        line = "todo=%s\ncount=%d\n" % (json.dumps(more), len(more))
        print(line)
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
                f.write(line)
        return
    kept = save(todo, a.got, a.results, a.mode, json.loads(a.trouble or "[]"))
    lines = ["| App | Part | Version | Result |", "| --- | --- | --- | --- |"]
    for r in kept:
        lines.append("| %s | %s%s | %s after %s | %s%s |" % (r["app"], r["role"], "" if r.get("profile", "default") == "default" else ", settings " + r["profile"], r["new"], r["old"], r["status"], " (confirmed)" if r.get("confirmed") else ""))
        for x in r["reasons"]:
            lines.append("| | | | %s: %s |" % (x["level"], x["text"].replace("|", "/").replace("\n", " ")))
    if not kept:
        lines = ["Nothing new to test."]
    print("\n".join(lines))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
