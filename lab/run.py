#!/usr/bin/env python3
"""One test of one part of one app on the simulated device that is running now (RULES.md, lab/device.sh starts it).

python3 -m lab.run --recipe recipes/linkmeter.json --role phone --old 0.2.351=old.apk --new 0.2.353=new.apk --out out [--before last.json]
Writes out/result.json (small, kept) and logs and pictures (kept for 30 days)."""
import argparse
import json
import os
import re
import shlex
import sys
import time

from . import judge, parse, profiles
from .adb import Adb, DeviceFailed, StepFailed
from .steps import Steps

TMP = "/data/local/tmp/lab"
STARTS = 5
SETTLE_FIRST, SETTLE_MORE, SETTLE_LOOK, SETTLE_MS = 60, 120, 15, 1000


class Run:
    def __init__(self, a, recipe):
        self.a = a
        self.r = recipe
        self.role = recipe["roles"][a.role]
        self.pkg = recipe["package"]
        self.t0 = time.time()
        os.makedirs(a.out, exist_ok=True)
        self.logf = open(os.path.join(a.out, "run.log"), "a", encoding="utf-8")
        self.adb = Adb(self.log, open(os.path.join(a.out, "device.log"), "w", encoding="utf-8"))
        self.sh = self.adb.sh
        self.uid = None
        self.steps = Steps(self)
        self.partner_on = False
        self.switches = profiles.table(self.role.get("switches", {}).get("on_off", {})).get(a.profile)
        if self.switches is None:
            sys.exit("no settings profile " + a.profile)
        self.events = {"grey": [], "crashes": [], "freezes": [], "kills": [], "kept": {}}
        self.old_v, self.old_apk = a.old.split("=", 1)
        self.new_v, self.new_apk = a.new.split("=", 1)
        self.res = {"v": 1, "app": recipe["app"], "role": a.role, "old": self.old_v, "new": self.new_v, "profile": a.profile, "sabotage": a.sabotage,
                    "events": self.events, "watches": [], "starts": {}, "apk_bytes": os.path.getsize(self.new_apk)}

    def log(self, s):
        line = "%6.1f  %s" % (time.time() - self.t0, s)
        print(line, flush=True)
        self.logf.write(line + "\n")
        self.logf.flush()

    def grey(self, check, text):
        self.log("GREY " + text)
        self.events["grey"].append({"check": check, "text": text})

    # ------------------------------------------------------------------------------------------- the device

    def device(self):
        self.adb.run(["root"], 60)
        time.sleep(3)
        self.adb.run(["wait-for-device"], 90)
        if "uid=0" not in self.sh("id"):
            raise DeviceFailed("the simulated device gives no root access")
        self.res["device"] = {"kind": self.role["device"], "android": self.adb.prop("ro.build.version.release"), "api": self.adb.prop("ro.build.version.sdk"),
                              "build": self.adb.prop("ro.build.id"), "low_ram": self.adb.prop("ro.config.low_ram") == "true",
                              "size": self.sh("wm size").strip().split(": ")[-1], "cores": self.sh("nproc").strip()}
        self.log("device: %s" % self.res["device"])
        self.sh("settings put global window_animation_scale 0; settings put global transition_animation_scale 0; settings put global animator_duration_scale 0; "
                "settings put system screen_off_timeout 1800000; settings put secure show_ime_with_hard_keyboard 0; settings put global stay_on_while_plugged_in 7; "
                "settings put global verifier_verify_adb_installs 0; settings put global package_verifier_enable 0; locksettings set-disabled true; "
                "input keyevent 224; wm dismiss-keyguard")
        if self.role["device"].startswith("tablet"):
            self.sh("settings put system font_scale 1.2")
        for ip in self.role.get("addresses", []):
            self.sh("ip addr add %s/32 dev lo" % ip)
            if ip not in self.sh("ip addr show dev lo"):
                raise DeviceFailed("the device did not take the test address " + ip)
        for ip in self.role.get("silent", []):
            self.sh("iptables -I OUTPUT -d %s -j DROP" % ip)
        self.sh("rm -rf %s; mkdir -p %s; chmod 777 %s" % (TMP, TMP, TMP))

    # ------------------------------------------------------------------------------------------- the app

    def main_screen(self):
        out = self.sh("cmd package resolve-activity --brief -c android.intent.category.LAUNCHER " + self.pkg).strip().splitlines()
        if not out or "/" not in out[-1]:
            raise StepFailed("the app has no screen to open")
        return out[-1].strip()

    def open(self):
        self.sh("input keyevent 224; wm dismiss-keyguard")
        return self.sh("am start -W -n %s" % self.main_screen(), 90)

    def alive(self):
        return bool(parse.pids(self.sh("ps -A -o PID,UID,NAME"), self.uid))

    def in_front(self):
        s = self.sh("dumpsys activity activities | grep -E 'ResumedActivity'")
        return self.pkg + "/" in s

    def leave(self):
        """Home first, then the end: an app that is ended while it is still drawing its first picture may rightly take that for a crash."""
        self.sh("input keyevent 3")
        time.sleep(1.5)
        self.sh("am force-stop " + self.pkg)

    def home(self):
        self.sh("input keyevent 3")
        time.sleep(2)

    def info(self):
        return parse.package(self.sh("dumpsys package " + self.pkg), self.pkg)

    def data_path(self, name):
        return "/data/data/%s/%s" % (self.pkg, name)

    def kept(self):
        files = {}
        out = {}
        mine = [[self.role["switches"]["file"], k] for k in self.switches]
        for name, key in self.role.get("keep", []) + mine:
            if key.startswith("select "):
                # a row in the app's own database, as sqlite3 on the device prints it
                said = self.sh("sqlite3 %s \"%s\"" % (self.data_path(name), key)).strip()
                if re.search(r"error|unable to open|not found", said, re.I):
                    raise StepFailed("the app's database could not be read: " + said[:150])
                out["%s in %s" % (key, name.split("/")[-1])] = said or None
                continue
            if name not in files:
                files[name] = self.sh("cat " + self.data_path(name))
            out["%s in %s" % (key, name.split("/")[-1])] = parse.kept(name, files[name], key)
        return out

    def starts(self, which):
        """Cold starts, kept and never judged."""
        got = []
        main = self.main_screen()
        for _ in range(STARTS):
            self.leave()
            time.sleep(2)
            ms = parse.start_ms(self.sh("am start -W -n " + main, 90))
            if ms is not None:
                got.append(ms)
            time.sleep(2)
        self.res["starts"][which] = {"ms": sorted(got), "frames": parse.frames(self.sh("dumpsys gfxinfo " + self.pkg))}
        self.log("starts of the %s version: %s ms" % (which, sorted(got)))

    def old(self):
        said = self.adb.install(self.old_apk)
        if "Success" not in said:
            raise StepFailed("version %s could not be installed to begin with: %s" % (self.old_v, said[-200:]))
        i = self.info()
        self.uid = i["uid"]
        if self.uid is None:
            raise StepFailed("Android does not say which user the app runs as")
        if i["version"] != self.old_v:
            self.log("the file says version %s, the release says %s" % (i["version"], self.old_v))
        self.sh("logcat -b all -c")
        for step in self.role.get("setup", []):
            self.setup(step)
        self.open()
        time.sleep(4)
        self.leave()
        for name, text in self.role.get("data", {}).items():
            if self.switches and name == self.role["switches"]["file"]:
                text = profiles.seed(name, text, self.switches)
            local = os.path.join(self.a.out, "data.tmp")
            with open(local, "w", encoding="utf-8") as f:
                f.write(text)
            self.adb.push(local, TMP + "/data.tmp")
            os.remove(local)
            p = self.data_path(name)
            self.sh("mkdir -p $(dirname {0}) && cp {1}/data.tmp {0} && chown {2}:{2} $(dirname {0}) {0} && chmod 660 {0} && chmod 771 $(dirname {0}) && restorecon -R /data/data/{3}".format(
                p, TMP, self.uid, self.pkg))
        self.open()
        time.sleep(6)
        self.use(self.old_v)
        self.seeded = self.kept()
        missing = [k for k, v in self.seeded.items() if v is None]
        if missing:
            raise StepFailed("version %s did not take the made-up data: %s" % (self.old_v, ", ".join(missing)))
        self.adb.shot(os.path.join(self.a.out, "old.png"))
        self.starts("old")
        time.sleep(3)
        self.home()
        old_crashes = parse.crashes(self.sh("logcat -b crash -d"), self.pkg)
        if old_crashes:
            self.res["old_crashed"] = old_crashes[0]["text"].splitlines()[:6]
            self.log("the old version crashed: %s" % self.res["old_crashed"])

    def setup(self, step):
        what = step[0]
        if what == "no-battery-limits":
            self.sh("dumpsys deviceidle whitelist +" + self.pkg)
        elif what == "allow":
            self.sh("appops set %s %s allow" % (self.pkg, step[1]))
        elif what == "no-internet":
            # the app talks to its stand-in partner (addresses on this device) and to nobody else
            for t in ("iptables", "ip6tables"):
                self.sh("%s -I OUTPUT -m owner --uid-owner %d ! -o lo -j REJECT" % (t, self.uid))
            if str(self.uid) not in self.sh("iptables -S OUTPUT") and "owner" not in self.sh("iptables -S OUTPUT"):
                raise DeviceFailed("the device could not cut the app off from the internet")
        elif what == "partner":
            self.partner_start()
        else:
            self.steps.do(step)

    def update(self):
        self.sh("logcat -b all -c")
        self.log("update from %s to %s" % (self.old_v, self.new_v))
        said = self.adb.install(self.new_apk)
        v = judge.install_verdict(said)
        if v:
            self.log("not installed: %s" % said)
            self.events["install"] = list(v)
            return False
        self.sabotage("installed")
        i = self.info()
        self.uid = i["uid"] or self.uid
        self.res["code"], self.res["target"], self.res["permissions"] = i["code"], i["target"], i["permissions"]
        time.sleep(10)  # whatever the app does by itself after an update
        self.open()
        time.sleep(8)
        self.events["opened"] = self.in_front() or self.alive()
        if not self.events["opened"]:
            return False
        after = self.kept()
        self.events["kept"] = {k: [self.seeded[k], after[k]] for k in after}
        lost = [k for k, (a, b) in self.events["kept"].items() if a != b]
        self.log("data after the update: %s" % ("all kept" if not lost else "LOST " + ", ".join(lost)))
        self.adb.shot(os.path.join(self.a.out, "new.png"))
        time.sleep(4)
        self.events["stayed"] = self.alive()
        if self.events["stayed"]:
            try:
                self.use(self.new_v)
            except StepFailed as e:
                self.events["lost"] = str(e)  # the version before it did the same step on this device a few minutes ago
            self.adb.shot(os.path.join(self.a.out, "used.png"))
        return True

    def use(self, version):
        """What the recipe says the app must be able to do. The old version goes first: only what works there can be a fault of the new one."""
        for step in self.role.get("does", []):
            self.steps.do(step)
            self.log("%s: %s" % (version, " ".join(str(x) for x in step)[:120]))

    # ------------------------------------------------------------------------------------------- steps after the update

    def still(self):
        """After the last rest: does the app still offer what it offered after the update? An app that quietly ended used no processor time either."""
        for step in self.role.get("still", []):
            try:
                self.steps.do(step)
            except StepFailed as e:
                self.events["gone"] = str(e)
                self.log("AFTER THE REST: %s" % e)
                return

    def sabotage(self, when):
        """The lab's own check, by hand only: a fault made on purpose has to come out red (RULES.md, "The lab's own check")."""
        kind = self.a.sabotage
        if kind == "crash" and when == "updated":
            self.log("ON PURPOSE: the app is made to crash")
            self.sh("am crash " + self.pkg)
            time.sleep(3)
        elif kind == "data" and when == "installed":
            self.log("ON PURPOSE: the made-up data is taken away")
            for name in self.role.get("data", {}):
                self.sh("rm -f " + self.data_path(name))
        elif kind == "gone" and when == "resting":
            self.log("ON PURPOSE: the app is ended")
            self.sh("am force-stop " + self.pkg)

    def partner_start(self):
        if not self.r.get("partner") or self.partner_on:
            return
        self.adb.push(self.a.partner, TMP + "/partner.jar")
        if self.role.get("partner_file"):
            src, dst = self.role["partner_file"]
            self.adb.push(os.path.join("partners", src), TMP + "/" + dst)
        args = " ".join(shlex.quote(x) for x in self.role.get("partner_args", []))
        self.sh("cd {0}; CLASSPATH={0}/partner.jar nohup app_process /system/bin {1} {2} > {0}/partner.log 2>&1 < /dev/null & sleep 1".format(
            TMP, self.r["partner"], args))
        self.partner_on = True

    def partner(self):
        """The stand-in uses the app, then breaks its connections in every way of the table; it holds what is left until the end."""
        if not self.r.get("partner") or not self.role.get("breaks", True):
            return
        self.partner_start()
        self.sh("touch %s/go" % TMP)
        end = time.time() + 240
        said = ""
        while time.time() < end:
            said = self.sh("cat %s/partner.log" % TMP)
            if "HOLDING" in said:
                break
            time.sleep(3)
        with open(os.path.join(self.a.out, "partner.log"), "w", encoding="utf-8") as f:
            f.write(said)
        m = re.search(r"^BREAKS made=(\d+) failed=(\d+) held=(\d+)", said, re.M)
        bad = [x[len("STEP failed "):] for x in said.splitlines() if x.startswith("STEP failed ")]
        self.res["breaks"] = {"made": int(m.group(1)), "failed": int(m.group(2)), "held": int(m.group(3))} if m else None
        self.log("the stand-in partner: %s %s" % (self.res["breaks"], bad or ""))
        for b in bad:
            self.grey("partner", "The stand-in partner could not finish a step: %s" % b[:200])
        if not m:
            raise StepFailed("the stand-in partner did not finish: %s" % (said.strip().splitlines() or ["it said nothing"])[-1][:200])
        if int(m.group(2)):
            first = next((x for x in said.splitlines() if x.startswith("CASE failed")), "")
            self.grey("partner", "The stand-in partner could not break %s of %d connections as planned: %s" % (m.group(2), int(m.group(1)) + int(m.group(2)), first[12:200]))

    # ------------------------------------------------------------------------------------------- the watch

    def sample(self):
        p = parse.pids(self.sh("ps -A -o PID,UID,NAME"), self.uid, self.role.get("also"))
        if not p:
            return {"up": float(self.sh("cat /proc/uptime").split()[0]), "procs": {}, "threads": {}}
        cmd = "echo UP $(cat /proc/uptime);" + "".join("echo PROC; cat /proc/{0}/stat; echo TASKS; cat /proc/{0}/task/*/stat;".format(x) for x, _ in p)
        return parse.sample(self.sh(cmd + " 2>/dev/null"))

    def settle(self):
        time.sleep(SETTLE_FIRST)
        end = time.time() + SETTLE_MORE
        while True:
            a = self.sample()
            time.sleep(SETTLE_LOOK)
            c = parse.cpu([a, self.sample()])
            if c is None or c["total_ms"] < SETTLE_MS:
                return True
            if time.time() >= end:
                return False

    def watch(self, w):
        off = w["screen"] == "off"
        self.sh("svc power stayon false; dumpsys battery unplug")
        if off:
            self.sh("input keyevent 223")
            time.sleep(3)
            self.sh("dumpsys deviceidle force-idle")
        settled = self.settle() if w.get("judged", True) else None
        self.sh("dumpsys batterystats --reset")
        self.sh("logcat -b main -b system -c")
        samples = [self.sample()]
        t_end = time.time() + w["seconds"]
        while time.time() < t_end:
            time.sleep(min(30, max(1, t_end - time.time())))
            samples.append(self.sample())
        c = parse.cpu(samples)
        if c is None:
            raise DeviceFailed("the device's clock stood still during the watch")
        state = self.sh("dumpsys power 2>/dev/null | grep -m1 mWakefulness=; dumpsys deviceidle get deep").split()
        b = parse.battery(self.sh("dumpsys batterystats --checkin " + self.pkg), self.uid)
        pids = parse.pids(self.sh("ps -A -o PID,UID,NAME"), self.uid)
        mem = {}
        count = {"threads": 0, "files": 0}
        for pid, _ in pids:
            for k, v in parse.meminfo(self.sh("dumpsys meminfo %d" % pid)).items():
                mem[k] = mem.get(k, 0) + v
            n = self.sh("ls /proc/%d/task | wc -l; ls /proc/%d/fd | wc -l" % (pid, pid)).split()
            if len(n) == 2 and n[0].isdigit() and n[1].isdigit():
                count["threads"] += int(n[0])
                count["files"] += int(n[1])
        lines = self.sh("logcat -b main -d -v brief", 60).splitlines()
        mine = {str(p) for p, _ in pids}
        out = {"name": w["name"], "says": w["says"], "judged": w.get("judged", True), "seconds": c["seconds"], "settled": settled, "state": " ".join(state),
               "total": parse.percent(c["total_ms"], c["seconds"]),
               "threads": {n: parse.percent(ms, c["seconds"]) for n, ms in sorted(c["threads"].items(), key=lambda x: -x[1]) if ms > 0},
               "android_cpu_ms": b["cpu_ms"], "processes": len(pids), "restarts": c["started_during"], "mem": mem, "thread_count": count["threads"], "open_files": count["files"],
               "wakelocks": sorted(set(b["wakelocks"]) | set(parse.wakelocks(self.sh("dumpsys power"), self.uid))), "wakelock_ms": b["wakelocks"],
               "alarms": parse.alarms(self.sh("dumpsys alarm"), self.pkg), "alarm_wakeups": b["alarms"], "jobs": parse.jobs(self.sh("dumpsys jobscheduler"), self.pkg),
               "net_bytes": b["net_bytes"], "log_lines": sum(1 for x in lines if (m := re.match(r"^\w/.*?\(\s*(\d+)\)", x)) and m.group(1) in mine)}
        self.res["watches"].append(out)
        top = list(out["threads"].items())[:4]
        self.log("%s: %.2f %% of a core in all over %.0f s; most: %s%s" % (w["name"], out["total"], out["seconds"], top, "" if settled is not False else " (it never became quiet first)"))
        self.sh("dumpsys deviceidle unforce; dumpsys battery reset; svc power stayon true; input keyevent 224; wm dismiss-keyguard")

    # ------------------------------------------------------------------------------------------- the end

    def collect(self):
        crash = self.sh("logcat -b crash -d")
        ev = self.sh("logcat -b events -d")
        for name, text in (("crash.log", crash), ("events.log", ev), ("main.log", self.sh("logcat -b main -b system -d", 90))):
            with open(os.path.join(self.a.out, name), "w", encoding="utf-8") as f:
                f.write(text[-3_000_000:])
        self.events["crashes"] = parse.crashes(crash, self.pkg)
        self.events["freezes"] = parse.freezes(ev, self.pkg)
        ends = parse.deaths(ev, self.pkg)
        self.events["kills"] = [k for k in ends if re.search(r"excessive|memory|lmk|\banr\b", k, re.I)]
        self.res["ended_by_android"] = ends[:10]  # the ordinary ones too (an update, a cached app let go), only for the reader
        size = self.sh("du -sk /data/data/" + self.pkg).split()
        self.res["data_kb"] = int(size[0]) if size and size[0].isdigit() else None

    def go(self):
        try:
            self.device()
            self.old()
            if self.update():
                ran = not self.events.get("lost")
                self.sabotage("updated")
                if ran:
                    try:
                        self.partner()
                    except StepFailed as e:
                        ran = False
                        self.grey("step", "Test out of date: %s." % e)
                self.sh("settings put global window_animation_scale 1; settings put global transition_animation_scale 1; settings put global animator_duration_scale 1")
                away = False
                for w in self.role["watches"] if ran else []:
                    if not w.get("front") and not away:
                        self.home()
                        away = True
                    if w is self.role["watches"][-1]:
                        self.sabotage("resting")
                    self.watch(w)
                if ran:
                    self.still()
                self.starts("new")
            self.collect()
        except StepFailed as e:
            self.grey("step", "Test out of date: %s." % e)
        except DeviceFailed as e:
            self.grey("device", "Device failed: %s." % e)
            try:
                self.collect()  # a crash that was seen before the device failed stays seen
            except (DeviceFailed, StepFailed):
                pass
        except Exception as e:  # a mistake in the lab itself never counts against the app
            import traceback
            self.log(traceback.format_exc())
            self.grey("lab", "The lab itself failed: %s: %s" % (type(e).__name__, str(e)[:200]))
        before = None
        if self.a.before and os.path.exists(self.a.before):
            with open(self.a.before, encoding="utf-8") as f:
                before = json.load(f)
        self.res["seconds"] = round(time.time() - self.t0)
        self.res["lab"] = os.environ.get("GITHUB_SHA", "")[:12]
        self.res["run"] = os.environ.get("GITHUB_RUN_ID", "")
        self.res["at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        self.res["status"], self.res["reasons"] = judge.judge(self.res, before, self.r.get("idle_limit", judge.IDLE_LIMIT))
        for c in self.events["crashes"]:
            c["text"] = "\n".join(c["text"].splitlines()[:20])
        with open(os.path.join(self.a.out, "result.json"), "w", encoding="utf-8") as f:
            json.dump(self.res, f, indent=1, sort_keys=True)
        self.log("RESULT %s" % self.res["status"].upper())
        for r in self.res["reasons"]:
            self.log("  %s: %s" % (r["level"], r["text"]))


def main(argv=None):
    p = argparse.ArgumentParser()
    for x in ("recipe", "role", "old", "new", "out"):
        p.add_argument("--" + x, required=True)
    p.add_argument("--partner", default="w/partner.jar")
    p.add_argument("--before")
    p.add_argument("--profile", default="default")
    p.add_argument("--sabotage", default="", choices=["", "crash", "data", "gone"])
    a = p.parse_args(argv)
    with open(a.recipe, encoding="utf-8") as f:
        Run(a, json.load(f)).go()
    return 0  # the result file says how it went; the job itself only fails when there is none


if __name__ == "__main__":
    sys.exit(main())
