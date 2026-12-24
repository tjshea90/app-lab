"""What a finished run means (RULES.md). Pure: takes the measurements, gives a status and reasons in plain words."""

IDLE_LIMIT = 3.0  # percent of one processor core, any one kind of thread, over the whole watch
MORE_MEMORY = (1.20, 10 * 1024)  # amber: 20 % and 10 MB more than the version tested before
MORE_SIZE = (1.20, 500 * 1024)
MORE_LOG = (2.0, 200)

ORDER = {"red": 3, "grey": 2, "amber": 1, "green": 0}

DEVICE_REFUSALS = ("INSUFFICIENT_STORAGE", "INTERNAL_ERROR", "MEDIA_UNAVAILABLE", "ABORTED", "CONTAINER_ERROR")


def install_verdict(said):
    """None: installed. Else ("red", why) for a refusal that is about the app, ("grey", why) for one about the device."""
    if "Success" in said:
        return None
    line = next((x for x in said.splitlines() if "INSTALL_" in x), said.strip()[-200:])
    if "INSTALL_" in line and not any(r in line for r in DEVICE_REFUSALS):
        return "red", line.strip()[-250:]
    return "grey", line.strip()[-250:]


def reason(level, check, text, **data):
    r = {"level": level, "check": check, "text": text}
    if data:
        r["data"] = data
    return r


def judge(res, before=None, limit=IDLE_LIMIT):
    """(status, reasons). before: the stored result of the version tested before this one, same app, part and device, or None."""
    e = res["events"]
    out = []
    v = res["new"]
    void = [c for c in e.get("crashes", []) if c["kind"] == "native" and not c["own"]]
    if void:
        return "grey", [reason("grey", "android-crash", "Android's own libraries crashed inside the app, so this run says nothing about it.",
                               lines=void[0]["text"].splitlines()[:6])]
    for c in e.get("crashes", []):
        lines = c["text"].splitlines()
        what = next((x for x in lines[1:] if x and not x.startswith("Process:")), lines[0])
        out.append(reason("red", "crash", "Version %s crashed: %s" % (v, what[:200]), lines=lines[:14]))
    if e.get("install"):
        level, why = e["install"]
        out.append(reason(level, "update", ("Version %s did not install over %s: %s" if level == "red" else
                                            "The device could not install %s over %s: %s") % ((v, res["old"], why))))
    if e.get("opened") is False:
        out.append(reason("red", "start", "Version %s did not open after the update." % v))
    elif e.get("stayed") is False:
        out.append(reason("red", "start", "Version %s opened after the update but did not stay open." % v))
    if e.get("lost"):
        out.append(reason("red", "does", "Version %s no longer does what %s did on the same device a few minutes earlier: %s." % (v, res["old"], e["lost"])))
    if e.get("gone"):
        out.append(reason("red", "gone", "After it had rested, version %s no longer did what it did right after the update: %s." % (v, e["gone"])))
    for name, (was, now) in sorted(e.get("kept", {}).items()):
        if was != now:
            out.append(reason("red", "data", "The update to %s lost made-up data: %s was \"%s\" and is now %s." % (
                v, name, was, "gone" if now is None else "\"%s\"" % now)))
    for w in res.get("watches", []):
        for name, pct in sorted(w["threads"].items(), key=lambda x: -x[1]):
            if pct > limit and w.get("judged", True):
                out.append(reason("red", "idle:" + w["name"], "While %s, the thread \"%s\" used %.1f %% of a processor core (limit %g %%)." % (
                    w["says"], name, pct, limit), thread=name, percent=pct, limit=limit))
    for g in e.get("grey", []):
        out.append(reason("grey", g["check"], g["text"]))
    out += ambers(res, before)
    if not out:
        return "green", []
    if (res.get("device") or {}).get("kind") == "tablet-arm":
        for r in out:
            r["text"] += " (Seen on the device that translates ARM code, not on a real ARM processor.)"
    out.sort(key=lambda r: -ORDER[r["level"]])
    return out[0]["level"], out


def ambers(res, before):
    e = res["events"]
    out = []
    for f in e.get("freezes", []):
        out.append(reason("amber", "freeze", "Android found the app not answering: %s" % f[:200]))
    for k in e.get("kills", []):
        out.append(reason("amber", "killed", "Android ended the app: %s" % k[:200]))
    if not before or (before.get("device") or {}).get("android") != (res.get("device") or {}).get("android"):
        return out  # nothing to compare with, or measured on another Android version
    old_v = before.get("new", "?")
    gone = set(before.get("permissions") or [])
    if gone:
        for p in sorted(set(res.get("permissions") or []) - gone):
            out.append(reason("amber", "permission", "Asks for a permission that %s did not: %s." % (old_v, p.split(".")[-1])))
    if more(res.get("apk_bytes"), before.get("apk_bytes"), MORE_SIZE):
        out.append(reason("amber", "size", "The app file grew from %.1f to %.1f MB since %s." % (
            before["apk_bytes"] / 1048576, res["apk_bytes"] / 1048576, old_v)))
    was = {w["name"]: w for w in before.get("watches", [])}
    for w in res.get("watches", []):
        b = was.get(w["name"])
        if not b:
            continue
        for kind, word in (("alarms", "alarm"), ("jobs", "job"), ("wakelocks", "wake lock")):
            for n in sorted(set(w.get(kind) or []) - set(b.get(kind) or [])):
                out.append(reason("amber", word.replace(" ", ""), "While %s: %s %s \"%s\" that %s did not have." % (
                    w["says"], "an" if word == "alarm" else "a", word, n, old_v)))
        if more((w.get("mem") or {}).get("total"), (b.get("mem") or {}).get("total"), MORE_MEMORY):
            out.append(reason("amber", "memory", "While %s, memory grew from %.0f to %.0f MB since %s." % (
                w["says"], b["mem"]["total"] / 1024, w["mem"]["total"] / 1024, old_v)))
        if more(w.get("log_lines"), b.get("log_lines"), MORE_LOG):
            out.append(reason("amber", "log", "While %s, the app wrote %d log lines; %s wrote %d." % (
                w["says"], w["log_lines"], old_v, b["log_lines"])))
    return out


def more(now, was, rule):
    return now is not None and was is not None and now > was * rule[0] and now - was > rule[1]


def reds(res):
    return {r["check"] for r in res.get("reasons", []) if r["level"] == "red"}


def confirm(first, second):
    """Two runs of the same thing on two machines: the result that is stored. Only a red seen in both, for the same reason, is confirmed."""
    res = dict(first)
    res["runs"] = 2 if second else 1
    if first["status"] != "red":
        res["confirmed"] = False
        return res
    both = reds(first) & reds(second) if second and second["status"] == "red" else set()
    res["confirmed"] = bool(both)
    if both:
        res["reasons"] = [r for r in first["reasons"] if r["level"] != "red" or r["check"] in both] + \
                         [dict(r, level="amber", text="Seen once, not in the second run: " + r["text"]) for r in first["reasons"]
                          if r["level"] == "red" and r["check"] not in both]
        return res
    if second is None or second["status"] == "grey":
        # the second machine could not say: the first run's finding stays open, unconfirmed, and the version is tested again
        res["status"] = "grey"
        res["reasons"] = [reason("grey", "second-run", "A first run found a problem, but the second one could not check it. Tested again next night.")] + \
                         [dict(r, level="amber", text="Seen once, not checked yet: " + r["text"]) if r["level"] == "red" else r for r in first["reasons"]]
        return res
    res["status"] = "amber"
    res["reasons"] = [dict(r, level="amber", text="Seen once, not in the second run: " + r["text"]) if r["level"] == "red" else r for r in first["reasons"]]
    return res
