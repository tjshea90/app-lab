"""Settings profiles (RULES.md): the app's own defaults, every switch on, every switch off, and a few mixes in which every pair of switches meets in all four ways.
Always the same list for the same switches, so a run can be repeated by its name. They look for faults only and say nothing about which setting is better."""
import itertools
import json
import random
import re


def table(switches):
    """{name: {switch: True or False}} in the order they are run. switches: {switch: the app's own default}"""
    names = sorted(switches)
    out = {"default": {}}
    if not names:
        return out
    out["all-on"] = {n: True for n in names}
    out["all-off"] = {n: False for n in names}
    left = {(a, x, b, y) for a, b in itertools.combinations(names, 2) for x in (True, False) for y in (True, False)}

    def covers(row):
        return {(a, row[a], b, row[b]) for a, b in itertools.combinations(names, 2)}
    for row in (dict(switches), out["all-on"], out["all-off"]):
        left -= covers(row)
    rnd = random.Random("|".join(names))
    while left:
        best, most = None, 0
        for _ in range(60):
            row = {n: rnd.random() < 0.5 for n in names}
            a, x, b, y = min(left)  # so that every round takes at least one pair away
            row[a], row[b] = x, y
            n = len(covers(row) & left)
            if n > most:
                best, most = row, n
        left -= covers(best)
        out["mix-%d" % (len(out) - 2)] = best
    return out


def seed(name, text, values):
    """The made-up data file with these switches set."""
    if name.endswith(".json"):
        d = json.loads(text)
        d.update(values)
        return json.dumps(d)
    for k, v in values.items():
        line = '<boolean name="%s" value="%s" />' % (k, "true" if v else "false")
        rx = r'<boolean name="%s" value="\w+" />' % re.escape(k)
        text = re.sub(rx, line, text) if re.search(rx, text) else text.replace("</map>", "    %s\n</map>" % line)
    return text
