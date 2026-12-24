"""Reads what Android prints. Pure functions: tested with recorded output, no device needed."""
import json
import re

TICK_MS = 10  # /proc counts processor time in hundredths of a second on every Android device


def stat_line(line):
    """(pid or tid, name, ticks used, start time) of one /proc/.../stat line, or None. The name may hold spaces and brackets."""
    i, j = line.find("("), line.rfind(")")
    if i <= 0 or j < i:
        return None
    f = line[j + 1:].split()
    try:
        return int(line[:i]), line[i + 1:j], int(f[11]) + int(f[12]), int(f[19])
    except (IndexError, ValueError):
        return None


def sample(text):
    """One look at the app's processes: 'UP <uptime>' then for each process 'PROC' + its stat line and 'TASKS' + its threads' lines."""
    s = {"up": None, "procs": {}, "threads": {}}
    where = None
    pid = None
    for line in text.splitlines():
        if line.startswith("UP "):
            s["up"] = float(line.split()[1])
        elif line.startswith("PROC"):
            where = "proc"
        elif line.startswith("TASKS"):
            where = "tasks"
        elif where and line[:1].isdigit():
            p = stat_line(line)
            if not p:
                continue
            if where == "proc":
                pid = p[0]
                s["procs"][(p[0], p[3])] = (p[1], p[2])
            else:
                s["threads"][(pid, p[0], p[3])] = (p[1], p[2])
    return s


def group(name):
    """Threads that differ only in a number are the same kind of thread."""
    return re.sub(r"\d+", "#", name)


ENDED = "(threads that ended)"


def cpu(samples):
    """Processor time between the first and the last sample: {"seconds", "total_ms", "threads": {name: ms}, "restarts"}.

    A thread or process that appears later began after the watch did, so all of its time counts. What a process used beyond its
    living threads belongs to threads that ended meanwhile."""
    good = [s for s in samples if s["up"] is not None]
    if len(good) < 2 or good[-1]["up"] <= good[0]["up"]:
        return None

    def spent(kind):
        first, last = {}, {}
        began = good[0]["up"] * 100  # start times are in hundredths of a second since the device started
        for n, s in enumerate(good):
            for k, (name, ticks) in s[kind].items():
                if k not in first:
                    # one that is older than the watch but was missed by the first look: what it used before isn't known, so it isn't counted
                    first[k] = ticks if n == 0 or k[-1] < began else 0
                last[k] = (name, ticks)
        return {k: (last[k][0], max(0, last[k][1] - first[k])) for k in last}

    procs, threads = spent("procs"), spent("threads")
    by, living = {}, {}
    for (pid, _, _), (name, t) in threads.items():
        living[pid] = living.get(pid, 0) + t
        g = group(name)
        by[g] = by.get(g, 0) + t * TICK_MS
    used = {}
    for (pid, _), (_, t) in procs.items():
        used[pid] = used.get(pid, 0) + t
    ended = sum(max(0, t - living.get(pid, 0)) for pid, t in used.items()) * TICK_MS
    if ended:
        by[ENDED] = ended
    return {"seconds": round(good[-1]["up"] - good[0]["up"], 1), "total_ms": sum(used.values()) * TICK_MS, "threads": by,
            "processes": len(used), "started_during": sum(1 for k in procs if k not in good[0]["procs"])}


def percent(ms, seconds):
    return round(ms / (seconds * 10.0), 2)


def pids(ps, uid, also=None):
    """[(pid, name)] of the app's processes in `ps -A -o PID,UID,NAME`; also = a pattern of other processes that work for the app."""
    out = []
    for line in ps.splitlines():
        f = line.split(None, 2)
        if len(f) == 3 and f[0].isdigit() and (f[1] == str(uid) or (also and re.search(also, f[2]))):
            out.append((int(f[0]), f[2].strip()))
    return out


def package(dump, pkg):
    """uid, version and granted permissions from `dumpsys package PKG`."""
    i = dump.find("Package [%s]" % pkg)
    d = dump[i:] if i >= 0 else ""
    # an updated system app has a second, "hidden" copy further down: only the first counts
    j = d.find("Hidden system packages:")
    d = d[:j] if j > 0 else d

    def one(rx):
        m = re.search(rx, d)
        return m.group(1) if m else None
    asked = []
    m = re.search(r"requested permissions:\n((?:\s{6,}\S.*\n)+)", d)
    if m:
        asked = sorted({x.strip().split(":")[0] for x in m.group(1).splitlines() if x.strip()})
    uid = one(r"\b(?:userId|appId|uid)=(\d+)")
    return {"uid": int(uid) if uid else None, "version": one(r"versionName=(\S+)"), "code": one(r"versionCode=(\d+)"),
            "permissions": asked, "target": one(r"targetSdk=(\d+)")}


def listening(tcp, port):
    """Does anything listen on this port (/proc/net/tcp and tcp6)?"""
    return re.search(r":%04X [0-9A-F]+:0000 0A" % port, tcp) is not None


def meminfo(text):
    """Kilobytes from `dumpsys meminfo PID` (its "App Summary" is the same from Android 10 to 17)."""
    out = {}
    for label, key in (("Java Heap", "java"), ("Native Heap", "native"), ("Code", "code"), ("Stack", "stack"), ("Graphics", "graphics"),
                       ("Private Other", "other"), ("System", "system")):
        m = re.search(r"^\s*%s:\s+(\d+)" % label, text, re.M)
        if m:
            out[key] = int(m.group(1))
    m = re.search(r"TOTAL PSS:\s+(\d+)|^\s*TOTAL:?\s+(\d+)", text, re.M)
    if m:
        out["total"] = int(m.group(1) or m.group(2))
    return out


def battery(text, uid):
    """Android's own battery record of one app (`dumpsys batterystats --checkin`): wake locks held in the background (ms), alarms that woke
    the device, jobs, processor time, network bytes."""
    out = {"wakelocks": {}, "alarms": {}, "jobs": {}, "net_bytes": 0, "cpu_ms": None}
    for line in text.splitlines():
        f = line.split(",")
        if len(f) < 5 or f[1] != str(uid) or f[2] != "l":
            continue
        kind, rest = f[3], f[4:]
        try:
            if kind == "wl":
                # name, then groups of "ms,letter,count,...": p = the ordinary (partial) wake lock
                name = rest[0]
                for i in range(1, len(rest) - 1):
                    if rest[i] == "p" and int(rest[i - 1]) > 0:
                        out["wakelocks"][name] = out["wakelocks"].get(name, 0) + int(rest[i - 1])
                        break
            elif kind == "wua":
                out["alarms"][rest[0]] = out["alarms"].get(rest[0], 0) + int(rest[1])
            elif kind == "jb":
                out["jobs"][rest[0]] = out["jobs"].get(rest[0], 0) + int(rest[2] if len(rest) > 2 else 1)
            elif kind == "nt":
                out["net_bytes"] = sum(int(x) for x in rest[:4])
            elif kind == "cpu":
                out["cpu_ms"] = int(rest[0]) + int(rest[1])
        except (ValueError, IndexError):
            continue
    return out


def alarms(text, pkg):
    """Names of the alarms the app has waiting (`dumpsys alarm`)."""
    names = set()
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if re.search(r"(RTC|ELAPSED)(_WAKEUP)?\s+#\d+: Alarm\{", line) and re.search(r"\b%s\}?" % re.escape(pkg), line):
            tag = ""
            for more in lines[i + 1:i + 6]:
                m = re.search(r"tag=(\S+)", more)
                if m:
                    tag = m.group(1)
                    break
                if "Alarm{" in more:
                    break
            names.add(re.sub(r"^\*\w+\*[:/]?", "", tag) or "(no name)")
    return sorted(names)


def jobs(text, pkg):
    """The app's waiting jobs (`dumpsys jobscheduler`)."""
    return sorted(set(re.findall(r"JOB #\S+: \S+ (?:<[^>]*>\s*)?(%s/\S+)" % re.escape(pkg), text)))


def wakelocks(text, uid):
    """Wake locks the app holds at this moment (`dumpsys power`)."""
    i = text.find("Wake Locks: size=")
    if i < 0:
        return []
    out = set()
    for line in text[i:].splitlines()[1:]:
        if not line.strip():
            break
        m = re.search(r"(\w*WAKE_LOCK)\s+'([^']*)'.*\(uid=(\d+)", line)
        if m and int(m.group(3)) == uid:
            out.add(m.group(1) + " " + m.group(2))
    return sorted(out)


def start_ms(text):
    """`am start -W`: milliseconds until the first picture, or None."""
    m = re.search(r"^TotalTime: (\d+)", text, re.M)
    return int(m.group(1)) if m and "Status: ok" in text else None


def frames(text):
    m = re.search(r"Total frames rendered: (\d+)", text)
    j = re.search(r"Janky frames: (\d+)", text)
    return {"frames": int(m.group(1)), "slow": int(j.group(1))} if m and j else None


def crashes(log, pkg):
    """The app's own ends in the crash log: [{"kind": "java"|"native", "who", "text", "own"}].

    own (native only): was a library of the app itself among the first frames? A crash in Android's own libraries says nothing about the app."""
    out = []
    lines = log.splitlines()
    tail = re.compile(r"\b[EF]\s+(?:AndroidRuntime|DEBUG|libc)\s*:\s?(.*)$")
    words = [(m.group(1) if (m := tail.search(x)) else None, x) for x in lines]
    i = 0
    while i < len(words):
        w = words[i][0]
        if w and w.startswith("FATAL EXCEPTION"):
            block = [w]
            j = i + 1
            while j < len(words) and words[j][0] is not None and not words[j][0].startswith(("FATAL EXCEPTION", "***")):
                block.append(words[j][0])
                j += 1
            m = re.search(r"^Process: ([^,\s]+)", "\n".join(block), re.M)
            if m and (m.group(1) == pkg or m.group(1).startswith(pkg + ":")):
                out.append({"kind": "java", "who": m.group(1), "text": "\n".join(block[:40]), "own": True})
            i = j
            continue
        if w and ">>> " in w and " <<<" in w:
            who = w.split(">>> ", 1)[1].split(" <<<", 1)[0]
            block = [w]
            j = i + 1
            while j < len(words) and words[j][0] is not None and not (words[j][0].startswith("*** ***") or ">>> " in words[j][0]):
                block.append(words[j][0])
                j += 1
            if who == pkg or who.startswith(pkg + ":"):
                first = [b for b in block if re.match(r"\s*#0?\d\s+pc ", b)][:8]
                own = any("/data/app/" in b and ".so" in b for b in first)
                out.append({"kind": "native", "who": who, "text": "\n".join(block[:40]), "own": own})
            i = j
            continue
        i += 1
    return out


def freezes(events, pkg):
    """"am_anr" lines of the event log that name the app: Android found it not answering."""
    return [x.split("am_anr", 1)[1].strip(" :")[:300] for x in events.splitlines() if "am_anr" in x and pkg in x]


def deaths(events, pkg):
    """Why Android ended the app's processes: am_kill lines of the event log."""
    out = []
    for x in events.splitlines():
        m = re.search(r"am_kill\s*: \[(.*)\]", x)
        if m and re.search(r",%s(?:[:,]|$)" % re.escape(pkg), m.group(1)):
            out.append(m.group(1).split(",", 3)[-1])
    return out


def kept(name, text, key):
    """One piece of an app's stored data: a preference (.xml), a value in a JSON file ("wl.0.title"), or a whole line of a text file."""
    if name.endswith(".xml"):
        return pref(text, key)
    if name.endswith(".json"):
        try:
            v = json.loads(text)
            for k in key.split("."):
                v = v[int(k)] if isinstance(v, list) else v[k]
        except (ValueError, KeyError, IndexError, TypeError):
            return None
        return v if isinstance(v, str) else json.dumps(v)
    return key if key in text.splitlines() else None


def pref(xml, name):
    """The value of one entry of a shared_prefs file as text (a set: its values, sorted, with commas), or None."""
    m = re.search(r'<(\w+) name="%s"(?: value="([^"]*)")?\s*(/?)>' % re.escape(name), xml)
    if not m:
        return None
    if m.group(2) is not None:
        return m.group(2)
    if m.group(3):
        return ""
    rest = xml[m.end():]
    body = rest[:rest.find("</%s>" % m.group(1))]
    if m.group(1) == "set":
        return ",".join(sorted(re.findall(r"<string>([^<]*)</string>", body)))
    return body
