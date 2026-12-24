#!/usr/bin/env python3
"""Writes the stored result of the version tested before this one, if there is one (judge.ambers compares with it)."""
import argparse
import json

from . import plan


def main(argv=None):
    p = argparse.ArgumentParser()
    for x in ("results", "app", "role", "version", "out"):
        p.add_argument("--" + x, required=True)
    p.add_argument("--profile", default="default")
    a = p.parse_args(argv)
    b = plan.last_good(a.results, a.app, a.role, a.version, a.profile)
    if b:
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(b, f)
        print("compared with %s" % b["new"])
    else:
        print("nothing to compare with yet")


if __name__ == "__main__":
    main()
