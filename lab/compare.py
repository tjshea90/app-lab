#!/usr/bin/env python3
"""Is B better than A? Two runs by hand of the same app part, several machines each, usually the current release (A) and a branch (B).

python3 -m lab.compare RUN_A RUN_B      (numbers of the runs on GitHub; reads the branch "results")
python3 -m lab.compare --runs LinkMeter  lists the runs by hand of one app, to see whether the current release was measured already
"better" or "worse" only when every machine of one side lies beyond every machine of the other, and the middle values differ by at least the smallest
difference that matters. Anything else is "can't tell". Start times are shown for the reader: a simulated device can't judge speed."""
import json
import os
import shutil
import subprocess
import sys
import tempfile

# name: (smallest difference that matters, in part of A; and in its own unit)
MATTERS = {"processor": (0.10, 0.05), "memory MB": (0.05, 2.0), "threads": (0.0, 2.0), "open files": (0.10, 5.0), "log lines": (0.20, 20.0), "network bytes": (0.20, 2000.0), "start ms (not judged)": (9.0, 9e9)}


def middle(xs):
    xs = sorted(xs)
    return xs[len(xs) // 2]


def numbers(res):
    out = {}
    for w in res.get("watches", []):
        if not w.get("processes"):
            continue  # the app had ended: its zeros are no achievement
        for name, v in (("processor", w.get("total")), ("memory MB", (w.get("mem") or {}).get("total", 0) / 1024 or None), ("threads", w.get("thread_count")),
                        ("open files", w.get("open_files")), ("log lines", w.get("log_lines")), ("network bytes", w.get("net_bytes"))):
            if v is not None:
                out[(w["name"], name)] = v
    ms = (res.get("starts", {}).get("new") or {}).get("ms")
    if ms:
        out[("", "start ms (not judged)")] = middle(ms)
    return out


def verdict(name, a, b):
    if len(a) < 3 or len(b) < 3:
        return "can't tell (needs three machines each)"
    part, unit = MATTERS[name]
    if abs(middle(b) - middle(a)) < max(unit, part * middle(a)):
        return "no difference that matters" if part < 9 else ""
    if max(b) < min(a):
        return "better"
    if min(b) > max(a):
        return "WORSE"
    return "can't tell"


def table(a, b):
    """[(role, watch, name, A's values, B's values, verdict)] from two lists of results."""
    out = []
    for role in sorted({r["role"] for r in a} & {r["role"] for r in b}):
        x, y = ([numbers(r) for r in side if r["role"] == role and r["status"] != "grey"] for side in (a, b))
        for watch in sorted({k[0] for n in x + y for k in n if k[0]}):
            a_, b_ = (sum(1 for n in side if any(k[0] == watch for k in n)) for side in (x, y))
            if (a_, b_) != (len(x), len(y)):
                out.append((role, watch, "app still running", [a_], [b_], "WORSE" if b_ < len(y) else "can't tell"))
        for key in sorted({k for n in x for k in n} & {k for n in y for k in n}):
            va, vb = sorted(n[key] for n in x if key in n), sorted(n[key] for n in y if key in n)
            out.append((role, key[0], key[1], va, vb, verdict(key[1], va, vb)))
    return out


def runs(folder, app):
    """One line for each run by hand of the app."""
    out = {}
    for run in sorted(os.listdir(folder)):
        for n in sorted(os.listdir(os.path.join(folder, run))):
            if n.endswith(".json"):
                with open(os.path.join(folder, run, n), encoding="utf-8") as f:
                    r = json.load(f)
                if r["app"].lower() == app.lower():
                    out.setdefault((run, r["old"], r["new"], r["role"], r.get("profile", "default") + (", FAULT MADE ON PURPOSE" if r.get("sabotage") else ""), r.get("lab", "")[:7]), []).append(r["status"])
    return ["%s  %s to %s, %s, settings %s, lab %s: %s" % (k + (" ".join(v),)) for k, v in out.items()]


def main():
    listing = len(sys.argv) == 3 and sys.argv[1] == "--runs"
    if not listing and (len(sys.argv) != 3 or not all(x.isdigit() for x in sys.argv[1:])):
        sys.exit(__doc__)
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    url = subprocess.run(["git", "-C", here, "remote", "get-url", "origin"], capture_output=True, text=True, check=True).stdout.strip()
    d = tempfile.mkdtemp()
    try:
        subprocess.run(["git", "clone", "-q", "--depth", "1", "--branch", "results", "--filter=blob:none", "--sparse", url, d], check=True)
        subprocess.run(["git", "-C", d, "sparse-checkout", "set"] + (["byhand"] if listing else ["byhand/" + x for x in sys.argv[1:]]), check=True)
        if listing:
            print("\n".join(runs(os.path.join(d, "byhand"), sys.argv[2])) or "none")
            return
        sides = []
        for x in sys.argv[1:]:
            got = []
            for n in sorted(os.listdir(os.path.join(d, "byhand", x))):
                if n.endswith(".json"):
                    with open(os.path.join(d, "byhand", x, n), encoding="utf-8") as f:
                        got.append(json.load(f))
            print("%s: %s" % (x, ", ".join("%s %s %s %s" % (r["app"], r["role"], r["new"], r["status"]) for r in got)))
            sides.append(got)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    for role, watch, name, a, b, v in table(*sides):
        print("%-8s %-10s %-22s A %-26s B %-26s %s" % (role, watch, name, " ".join("%g" % round(x, 2) for x in a), " ".join("%g" % round(x, 2) for x in b), v))


if __name__ == "__main__":
    main()
