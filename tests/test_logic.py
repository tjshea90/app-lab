"""The lab's own logic, without a device."""
import copy
import argparse
import contextlib
import glob
import io
import json
import os
import tempfile
import unittest

from lab import compare, judge, note, parse, plan, profiles, save, turn


def stat(pid, name, ticks, start):
    f = ["S", "1"] + ["0"] * 9 + [str(ticks), "0"] + ["0"] * 6 + [str(start), "0", "0"]
    return "%d (%s) %s" % (pid, name, " ".join(f))


def look(up, procs):
    """procs: {pid: (name, ticks, start, {tid: (name, ticks, start)})}"""
    out = ["UP %s 100.0" % up]
    for pid, (name, t, st, th) in procs.items():
        out += ["PROC", stat(pid, name, t, st), "TASKS"] + [stat(tid, n, x, s) for tid, (n, x, s) in th.items()]
    return parse.sample("\n".join(out))


def run(**kw):
    r = {"app": "A", "role": "phone", "old": "1.0", "new": "1.1", "apk_bytes": 1000, "permissions": ["android.permission.INTERNET"],
         "events": {"grey": [], "crashes": [], "freezes": [], "kills": [], "kept": {"mode in cfg.xml": ["phone", "phone"]}, "opened": True, "stayed": True},
         "watches": [{"name": "asleep", "says": "it lay still", "threads": {"main": 0.1}, "alarms": [], "jobs": [], "wakelocks": [], "mem": {"total": 50000}, "log_lines": 3}]}
    r.update(kw)
    return r


class Cpu(unittest.TestCase):
    def test_a_name_with_brackets_and_spaces(self):
        self.assertEqual(parse.stat_line(stat(7, "a (b) c", 12, 99)), (7, "a (b) c", 12, 99))

    def test_a_busy_thread_is_found_and_threads_of_one_kind_count_together(self):
        a = look(1000, {5: ("app", 100, 1, {5: ("main", 50, 1), 6: ("fast-relay", 50, 2), 7: ("pool-1-thread-1", 0, 3), 8: ("pool-1-thread-2", 0, 3)})})
        b = look(1300, {5: ("app", 21100, 1, {5: ("main", 51, 1), 6: ("fast-relay", 20050, 2), 7: ("pool-1-thread-1", 500, 3), 8: ("pool-1-thread-2", 499, 3)})})
        c = parse.cpu([a, b])
        self.assertEqual(parse.percent(c["threads"]["fast-relay"], c["seconds"]), 66.67)
        self.assertEqual(c["threads"]["pool-#-thread-#"], 9990)
        self.assertEqual(c["threads"]["main"], 10)

    def test_threads_that_came_and_went_are_not_lost(self):
        a = look(1000, {5: ("app", 100, 1, {5: ("main", 100, 1)})})
        b = look(1030, {5: ("app", 400, 1, {5: ("main", 100, 1), 9: ("w", 100, 101000)})})
        c = look(1300, {5: ("app", 3100, 1, {5: ("main", 100, 1)})})
        r = parse.cpu([a, b, c])
        self.assertEqual(r["total_ms"], 30000)
        self.assertEqual(r["threads"][parse.ENDED] + r["threads"]["w"], 30000)

    def test_a_process_that_starts_again_counts_from_zero(self):
        a = look(1000, {5: ("app", 5000, 1, {5: ("main", 5000, 1)})})
        b = look(1300, {8: ("app", 700, 109000, {8: ("main", 700, 109000)})})
        r = parse.cpu([a, b])
        self.assertEqual((r["total_ms"], r["started_during"]), (7000, 1))

    def test_a_first_look_that_saw_nothing_does_not_charge_the_app_its_whole_life(self):
        b = look(1030, {5: ("app", 900, 2000, {5: ("main", 900, 2000)})})
        c = look(1300, {5: ("app", 910, 2000, {5: ("main", 910, 2000)})})
        self.assertEqual(parse.cpu([look(1000, {}), b, c])["total_ms"], 100)

    def test_no_process_at_all_is_quiet_not_an_error(self):
        r = parse.cpu([look(1000, {}), look(1300, {})])
        self.assertEqual((r["total_ms"], r["threads"]), (0, {}))

    def test_one_sample_says_nothing(self):
        self.assertIsNone(parse.cpu([look(1000, {})]))


class Judge(unittest.TestCase):
    def test_green(self):
        self.assertEqual(judge.judge(run()), ("green", []))

    def test_the_limit_is_fixed_and_strict(self):
        at, over = run(), run()
        at["watches"][0]["threads"] = {"x": 3.0}
        over["watches"][0]["threads"] = {"x": 3.01, "y": 80.0}
        self.assertEqual(judge.judge(at)[0], "green")
        s, why = judge.judge(over)
        self.assertEqual(s, "red")
        self.assertEqual([r["check"] for r in why], ["idle:asleep", "idle:asleep"])

    def test_a_watch_that_is_only_kept(self):
        r = run()
        r["watches"][0].update(judged=False, threads={"decoder": 60.0})
        self.assertEqual(judge.judge(r), ("green", []))

    def test_a_fault_that_is_also_in_the_version_before_is_still_red(self):
        r = run()
        r["watches"][0]["threads"] = {"fast-relay": 70.0}
        self.assertEqual(judge.judge(r, copy.deepcopy(dict(r, new="1.0")))[0], "red")

    def test_lost_data(self):
        for now in (None, "tablet"):
            r = run()
            r["events"]["kept"] = {"mode in cfg.xml": ["phone", now]}
            self.assertEqual(judge.judge(r)[0], "red")

    def test_a_real_crash_as_android_17_writes_it(self):
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "crash-real.txt"), encoding="utf-8") as f:
            log = f.read()
        got = parse.crashes(log, "com.tj.linkmeter")
        self.assertEqual([(c["kind"], c["who"], c["own"]) for c in got], [("java", "com.tj.linkmeter", True)])
        self.assertIn("CrashedByAdbException", got[0]["text"])
        self.assertEqual(parse.crashes(log, "com.tj"), [])

    def test_own_crash_is_red_and_androids_own_is_grey(self):
        r = run()
        r["events"]["crashes"] = [{"kind": "java", "who": "a", "own": True, "text": "FATAL EXCEPTION: main\nProcess: a, PID: 1\njava.lang.IllegalStateException: x"}]
        s, why = judge.judge(r)
        self.assertEqual(s, "red")
        self.assertIn("IllegalStateException", why[0]["text"])
        r["events"]["crashes"].append({"kind": "native", "who": "a", "own": False, "text": "pid: 1 >>> a <<<"})
        self.assertEqual(judge.judge(r)[0], "grey")

    def test_a_step_that_was_not_found_is_grey_but_hides_no_crash(self):
        r = run()
        r["events"]["grey"] = [{"check": "step", "text": "Test out of date: no port."}]
        self.assertEqual(judge.judge(r)[0], "grey")
        r["events"]["crashes"] = [{"kind": "java", "who": "a", "own": True, "text": "FATAL EXCEPTION: main\nx"}]
        self.assertEqual(judge.judge(r)[0], "red")

    def test_install(self):
        self.assertIsNone(judge.install_verdict("Performing Streamed Install\nSuccess"))
        self.assertEqual(judge.install_verdict("Failure [INSTALL_FAILED_UPDATE_INCOMPATIBLE: signatures do not match]")[0], "red")
        self.assertEqual(judge.install_verdict("Failure [INSTALL_FAILED_INSUFFICIENT_STORAGE]")[0], "grey")
        self.assertEqual(judge.install_verdict("adb: failed to stat x")[0], "grey")

    def test_amber_only_against_the_version_before(self):
        now = run()
        now["watches"][0].update(alarms=["com.a/.Tick"], mem={"total": 90000}, log_lines=900)
        now["permissions"] = ["android.permission.INTERNET", "android.permission.CAMERA"]
        self.assertEqual(judge.judge(now), ("green", []))
        s, why = judge.judge(now, run(new="1.0"))
        self.assertEqual(s, "amber")
        self.assertEqual({r["check"] for r in why}, {"alarm", "memory", "log", "permission"})


class Confirm(unittest.TestCase):
    def red(self, *checks):
        return {"status": "red", "reasons": [judge.reason("red", c, c) for c in checks], "events": {}}

    def test_only_the_same_reason_twice(self):
        r = judge.confirm(self.red("idle:asleep", "crash"), self.red("idle:asleep"))
        self.assertTrue(r["confirmed"])
        self.assertEqual([x["level"] for x in r["reasons"]], ["red", "amber"])
        r = judge.confirm(self.red("crash"), self.red("idle:asleep"))
        self.assertEqual((r["status"], r["confirmed"]), ("amber", False))
        r = judge.confirm(self.red("crash"), {"status": "green", "reasons": []})
        self.assertEqual((r["status"], r["confirmed"]), ("amber", False))

    def test_a_second_run_that_could_not_say_leaves_it_open(self):
        for two in (None, {"status": "grey", "reasons": []}):
            r = judge.confirm(self.red("crash"), two)
            self.assertEqual((r["status"], r["confirmed"]), ("grey", False))

    def test_green_stays_green(self):
        self.assertEqual(judge.confirm({"status": "green", "reasons": []}, None)["status"], "green")


class Plan(unittest.TestCase):
    REL = [{"tag_name": "v0.2.%d" % n, "draft": False, "prerelease": False, "assets": [{"name": "LinkMeter-0.2.%d.apk" % n}]} for n in (353, 351, 350)]

    def test_newest_against_the_one_before_and_only_once(self):
        with tempfile.TemporaryDirectory() as d:
            todo, _ = plan.tonight(d, "LinkMeter", lambda repo: self.REL)
            self.assertEqual({(t["old"], t["new"], t["role"]) for t in todo}, {("0.2.351", "0.2.353", "phone"), ("0.2.351", "0.2.353", "tablet")})
            kept = save.save(todo[:1], d, d, "nightly")  # no result file at all: the device failed
            self.assertEqual(kept[0]["status"], "grey")
            self.assertEqual(len(plan.tonight(d, "LinkMeter", lambda repo: self.REL)[0]), 2)
            for _ in range(2):
                save.save(todo[:1], d, d, "nightly")
            self.assertEqual([t["role"] for t in plan.tonight(d, "LinkMeter", lambda repo: self.REL)[0]], [todo[1]["role"]])  # three grey nights are enough

    def put(self, d, app, version, n=1, role="phone", **r):
        p = os.path.join(d, "results", app, version)
        os.makedirs(p, exist_ok=True)
        with open(os.path.join(p, "%s.%d.json" % (role, n)), "w") as f:
            json.dump(dict({"status": "green", "profile": "default", "new": version, "recipe": "r"}, **r), f)

    def test_a_repair_is_tested_over_a_version_that_works(self):
        with tempfile.TemporaryDirectory() as d:
            self.put(d, "LinkMeter", "0.2.351", status="red", confirmed=True)
            self.assertEqual(plan.base(d, "LinkMeter", "phone", ["0.2.353", "0.2.351", "0.2.350"]), "0.2.350")
            self.assertEqual(plan.base(d, "LinkMeter", "tablet", ["0.2.353", "0.2.351", "0.2.350"]), "0.2.351")
            self.put(d, "LinkMeter", "0.2.350", status="red", confirmed=True)
            self.assertEqual(plan.base(d, "LinkMeter", "phone", ["0.2.353", "0.2.351", "0.2.350"]), "0.2.351")

    def test_one_app_that_cannot_be_read_costs_the_others_nothing(self):
        def got(repo):
            if repo == "tjshea90/TikLive":
                raise OSError("HTTP Error 404: Not Found")
            return self.REL if repo == "tjshea90/LinkMeter" else []
        with tempfile.TemporaryDirectory() as d:
            todo, trouble = plan.tonight(d, None, got)
            self.assertEqual({t["app"] for t in todo}, {"LinkMeter"})
            self.assertTrue(any(x.startswith("TikLive: its releases could not be read") for x in trouble), trouble)
            self.assertTrue(any(x.startswith("Kestrel: no two releases") for x in trouble), trouble)
            save.save([], d, d, "nightly", trouble)
            with open(os.path.join(d, "last-run.json")) as f:
                self.assertEqual(json.load(f)["trouble"], trouble)

    def test_versions_in_order(self):
        vs = ["0.3.0-alpha9", "0.3.0-alpha171", "0.3.0-beta1", "0.3.0", "0.3.1-alpha1", "0.3.1"]
        self.assertEqual(sorted(reversed(vs), key=plan.version_key), vs)
        self.assertEqual(max(["m9-old", "m37-new", "m8-x"], key=plan.version_key), "m37-new")

    def test_the_mix_with_an_open_fault_comes_first_then_the_one_that_waited_longest(self):
        r = {"app": "X", "repo": "o/x", "file": "X-{version}.apk", "roles": {"p": {"device": "tablet", "switches": {"file": "f", "on_off": {"a": True, "b": False, "c": True}}}}}
        turn_ = lambda d, v: plan.one_profile(d, r, "recipes/x.json", "r", [v, "1.0"])[0]["profile"]
        with tempfile.TemporaryDirectory() as d:
            self.put(d, "X", "2.0", 1, "p", profile="all-on")
            self.put(d, "X", "2.0", 2, "p", profile="mix-2", status="red", confirmed=True)
            self.assertEqual(turn_(d, "3.0"), "mix-2")
            self.put(d, "X", "3.0", 1, "p", profile="mix-2")
            self.assertEqual(turn_(d, "3.0"), "all-off")  # never had its turn; all-on had it with 2.0
            self.put(d, "X", "3.0", 2, "p", profile="all-off")
            self.put(d, "X", "3.0", 3, "p", profile="mix-1")
            self.put(d, "X", "3.0", 4, "p", profile="mix-3")
            self.assertEqual(turn_(d, "3.0"), "all-on")

    def test_a_fault_made_on_purpose_only_by_hand(self):
        with contextlib.redirect_stdout(io.StringIO()) as said:
            plan.main(["--results", "/nowhere", "--app", "LinkMeter", "--old", "0.2.351", "--new", "0.2.353", "--role", "phone", "--sabotage", "gone"])
        t = json.loads(said.getvalue().splitlines()[0][5:])[0]
        self.assertEqual((t["sabotage"], t["id"]), ("gone", "LinkMeter-phone-gone-0.2.353-1"))
        with self.assertRaises(SystemExit):
            plan.main(["--results", "/nowhere", "--app", "LinkMeter", "--sabotage", "gone"])

    def test_a_result_ends_it(self):
        with tempfile.TemporaryDirectory() as d:
            todo, _ = plan.tonight(d, "LinkMeter", lambda repo: self.REL)
            os.makedirs(os.path.join(d, "result-" + todo[0]["id"]))
            with open(os.path.join(d, "result-" + todo[0]["id"], "result.json"), "w") as f:
                json.dump(dict(run(new=todo[0]["new"]), status="green", reasons=[]), f)
            save.save(todo[:1], d, d, "nightly")
            left, _ = plan.tonight(d, "LinkMeter", lambda repo: self.REL)
            self.assertEqual([t["role"] for t in left], [todo[1]["role"]])
            with open(os.path.join(d, "last-run.json")) as f:
                self.assertEqual(json.load(f)["tested"][0]["status"], "green")
            self.assertEqual(plan.last_good(d, "LinkMeter", todo[0]["role"], "0.2.360")["new"], "0.2.353")
            self.assertIsNone(plan.last_good(d, "LinkMeter", todo[0]["role"], "0.2.353"))

    def test_versions_sort_as_numbers(self):
        r = {"file": "X-{version}.apk"}
        got = [{"tag_name": t, "assets": [{"name": "X-%s.apk" % t[1:]}]} for t in ("v1.0.9", "v1.0.52", "v1.0.6")] + [{"tag_name": "v2", "assets": []}]
        self.assertEqual(plan.versions(r, got), ["1.0.52", "1.0.9", "1.0.6"])


class Recipes(unittest.TestCase):
    def test_every_recipe_can_be_read(self):
        root = os.path.join(os.path.dirname(__file__), "..", "recipes")
        for n in os.listdir(root):
            with open(os.path.join(root, n)) as f:
                r = json.load(f)
            for role in r["roles"].values():
                self.assertIn(role["device"], ("phone", "tablet", "tablet-arm"))
                self.assertTrue(role["watches"])
                for name, key in role["keep"]:
                    if not key.startswith("select "):
                        self.assertIsNotNone(parse.kept(name, role["data"][name], key), key)


class Profiles(unittest.TestCase):
    SW = {"a": True, "b": False, "c": True, "d": False, "e": True}

    def test_every_pair_of_switches_meets_in_all_four_ways(self):
        t = profiles.table(self.SW)
        rows = [dict(self.SW, **r) for r in t.values()]
        for x in self.SW:
            for y in self.SW:
                if x < y:
                    self.assertEqual({(r[x], r[y]) for r in rows}, {(p, q) for p in (True, False) for q in (True, False)})
        self.assertEqual(t, profiles.table(self.SW))  # the same name always means the same settings
        self.assertLessEqual(len(profiles.table({"s%d" % i: True for i in range(19)})), 13)

    def test_seeds(self):
        x = profiles.seed("shared_prefs/a.xml", '<map>\n    <boolean name="a" value="true" />\n</map>\n', {"a": False, "b": True})
        self.assertEqual((parse.kept("a.xml", x, "a"), parse.kept("a.xml", x, "b")), ("false", "true"))
        j = profiles.seed("s.json", '{"a": true, "n": {"t": ["x", "y"]}}', {"a": False})
        self.assertEqual((parse.kept("s.json", j, "a"), parse.kept("s.json", j, "n.t.1"), parse.kept("s.json", j, "zz")), ("false", "y", None))

    def test_profiles_take_turns_only_when_nothing_is_new(self):
        r = {"app": "X", "repo": "o/x", "file": "X-{version}.apk", "roles": {"p": {"device": "tablet", "switches": {"file": "f", "on_off": self.SW}}}}
        with tempfile.TemporaryDirectory() as d:
            def keep(profile, status="green"):
                p = os.path.join(d, "results", "X", "2.0")
                os.makedirs(p, exist_ok=True)
                with open(os.path.join(p, "p.%d.json" % (1 + len(os.listdir(p)))), "w") as f:
                    json.dump({"status": status, "profile": profile, "new": "2.0", "recipe": "r"}, f)
            keep("default")
            got = [x["profile"] for x in plan.one_profile(d, r, "recipes/x.json", "r", ["2.0", "1.0"])]
            self.assertEqual(got, ["all-on"])
            keep("all-on")
            got = plan.one_profile(d, r, "recipes/x.json", "r", ["2.0", "1.0"])
            self.assertEqual((got[0]["profile"], got[0]["id"], save.second(got[0])["id"]), ("all-off", "X-p-2.0-all-off-1", "X-p-2.0-all-off-2"))
            for name in profiles.table(self.SW):
                keep(name)
            self.assertEqual(plan.one_profile(d, r, "recipes/x.json", "r", ["2.0", "1.0"]), [])

    def test_release_names_of_every_recipe(self):
        def rel(tag, file, **k):
            return dict({"tag_name": tag, "draft": False, "prerelease": False, "assets": [{"name": file}]}, **k)
        k = {"tag": "kestrel-g-v{version}", "file": "kestrel-g-{version}.apk", "prereleases": True}
        self.assertEqual(plan.versions(k, [rel("zz-probe-1", "x"), rel("kestrel-g-v0.3.0-alpha99", "kestrel-g-0.3.0-alpha99.apk", prerelease=True),
                                           rel("kestrel-g-v0.3.0-alpha171", "kestrel-g-0.3.0-alpha171.apk", prerelease=True)]), ["0.3.0-alpha171", "0.3.0-alpha99"])
        y = {"tag": "{version}", "file": "YTLite-{version}.apk"}
        self.assertEqual(plan.versions(y, [rel("m9-old", "YTLite-m9-old.apk"), rel("m37-quick-start", "YTLite-m37-quick-start.apk")]), ["m37-quick-start", "m9-old"])
        self.assertEqual(plan.versions({"file": "L-{version}.apk"}, [rel("v1.2", "L-1.2.apk"), rel("v1.3", "L-1.3.apk", prerelease=True)]), ["1.2"])

    def test_what_the_old_version_could_do_counts_against_the_new_one(self):
        res = {"new": "2", "old": "1", "watches": [], "events": {"lost": "the keyboard did not show for a text box", "opened": True, "stayed": True}}
        status, why = judge.judge(res)
        self.assertEqual((status, why[0]["check"]), ("red", "does"))

    def test_quiet_because_it_ended_is_a_fault(self):
        res = {"new": "2", "old": "1", "watches": [], "device": {"kind": "tablet-arm"}, "events": {"gone": "the app did not open its port 8765", "opened": True, "stayed": True}}
        status, why = judge.judge(res)
        self.assertEqual((status, why[0]["check"]), ("red", "gone"))
        self.assertIn("translates ARM code", why[0]["text"])

    def test_every_recipe_names_only_known_steps(self):
        from lab.steps import Steps
        for p in glob.glob("recipes/*.json"):
            with open(p, encoding="utf-8") as f:
                r = json.load(f)
            for role in r["roles"].values():
                for s in role.get("does", []) + role.get("still", []) + [x for x in role.get("setup", []) if x[0] not in ("no-battery-limits", "allow", "no-internet", "partner")]:
                    self.assertTrue(hasattr(Steps, "do_" + s[0].replace("-", "_")), s)
                sw = role.get("switches")
                if sw:
                    self.assertIn(sw["file"], role["data"])


class Improve(unittest.TestCase):
    """The tools of the automatic improvement runs (IMPROVE.md)."""

    def do(self, d, t, what, **k):
        a = argparse.Namespace(**dict({x: "" for x in ("app", "did", "says", "why", "version", "shown", "look", "undo", "branch", "area")}, what=what, **k))
        return note.change(d, a, t)

    def book(self):
        return {"v": 1, "running": None, "log": [], "ideas": []}

    def test_never_two_at_once_and_a_cut_off_run_is_carried_on(self):
        d = self.do(self.book(), "2026-12-24T10:00:00Z", "start", app="Kestrel")
        d = self.do(d, "2026-12-24T11:00:00Z", "step", says="test written", branch="claude/x")
        with self.assertRaisesRegex(SystemExit, "Never two at once"):
            self.do(d, "2026-12-24T12:00:00Z", "start", app="Swoop")
        with self.assertRaisesRegex(SystemExit, "Finish that one first"):
            self.do(d, "2026-12-24T16:00:00Z", "start", app="Swoop")
        with contextlib.redirect_stdout(io.StringIO()) as said:
            d = self.do(d, "2026-12-24T16:00:00Z", "start", app="Kestrel")
        self.assertIn("claude/x, last step: test written", said.getvalue())
        self.assertEqual(d["running"]["since"], "2026-12-24T10:00:00Z")

    def test_a_run_can_not_be_carried_on_for_ever_and_an_undo_closes_it(self):
        d = self.do(self.book(), "2026-12-24T00:00:00Z", "start", app="Swoop")
        with contextlib.redirect_stdout(io.StringIO()):
            for h in ("05", "10"):
                d = self.do(d, "2026-12-24T%s:00:00Z" % h, "start", app="Swoop")
            with self.assertRaisesRegex(SystemExit, "Close it"):
                self.do(d, "2026-12-24T15:00:00Z", "start", app="Swoop")
        d = self.do(d, "2026-12-24T15:00:00Z", "done", app="Swoop", did="released", version="9", says="a", shown="b", look="c", undo="d")
        d = self.do(d, "2026-12-25T00:00:00Z", "start", app="Swoop")
        d = self.do(d, "2026-12-25T01:00:00Z", "undone", app="Swoop", version="9", says="the owner said so")
        self.assertEqual((d["running"], d["log"][0]["undone"]["says"]), (None, "the owner said so"))

    def test_unfinished_work_goes_first_but_not_for_ever(self):
        d = self.do(self.book(), "2026-12-24T00:00:00Z", "start", app="Swoop")
        d = self.do(d, "2026-12-24T01:00:00Z", "step", says="built", branch="claude/improve-x")
        d = self.do(d, "2026-12-24T02:00:00Z", "done", app="Swoop", did="stopped", says="reviewer missing")
        self.assertEqual(note.unfinished(d["log"], "Swoop")["branch"], "claude/improve-x")
        a = {"Swoop": {"red": "", "last": "2026-12-24T02:00:00Z", "busy": False, "open": True}, "Kestrel": {"red": "", "last": "", "busy": False}}
        self.assertEqual(turn.order(a, "2026-12-26T00:00:00Z"), ["Swoop", "Kestrel"])
        d = self.do(d, "2026-12-26T00:00:00Z", "start", app="Swoop")
        d = self.do(d, "2026-12-26T01:00:00Z", "step", says="again", branch="claude/improve-x")
        d = self.do(d, "2026-12-26T02:00:00Z", "done", app="Swoop", did="stopped", says="still missing")
        self.assertIsNone(note.unfinished(d["log"], "Swoop"))
        self.assertIsNone(note.unfinished(d["log"], "Kestrel"))

    def test_an_app_that_ended_is_not_better(self):
        def res(n):
            return {"app": "X", "role": "p", "status": "green", "watches": [{"name": "asleep", "total": 0.0 if not n else 1.0, "processes": n, "mem": {"total": 9999}, "thread_count": n * 9, "open_files": n, "log_lines": 0, "net_bytes": 0}]}
        got = compare.table([res(1)] * 3, [res(0)] * 3)
        self.assertEqual([x[5] for x in got], ["WORSE"])

    def test_an_update_needs_its_whole_story(self):
        d = self.do(self.book(), "2026-12-24T10:00:00Z", "start", app="Swoop")
        with self.assertRaisesRegex(SystemExit, "--undo"):
            self.do(d, "2026-12-24T11:00:00Z", "done", app="Swoop", did="released", version="1", says="x", shown="y", look="z")
        d = self.do(d, "2026-12-24T11:00:00Z", "done", app="Swoop", did="nothing", says="looked at the start")
        self.assertEqual((d["running"], d["log"][0]["did"]), (None, "nothing"))
        with self.assertRaises(SystemExit):
            self.do(d, "2026-12-24T11:00:00Z", "done", app="Swoop", did="nothing", says="again")
        with self.assertRaisesRegex(SystemExit, "too long"):
            self.do(d, "2026-12-24T11:00:00Z", "idea", app="Swoop", says="x" * 401, why="y")

    def test_whose_turn(self):
        z = "T10:00:00Z"
        a = {"A": {"red": "", "last": "2026-12-10" + z, "busy": False}, "B": {"red": "", "last": "", "busy": False}, "C": {"red": "2026-12-24" + z, "last": "2026-12-23" + z, "busy": False},
             "D": {"red": "2026-12-24" + z, "last": "", "busy": True}, "E": {"red": "2026-12-20" + z, "last": "2026-12-22" + z, "busy": False}, "F": {"red": "2026-12-01" + z, "last": "2026-12-09" + z, "busy": False}}
        # E: its fault is no news and it had its run two days ago; F: no news either, but its week is over
        self.assertEqual(turn.order(a, "2026-12-25" + z), ["C", "B", "F", "A"])
        self.assertEqual(turn.at_work([("main", 0, True), ("claude/a", 2, False), ("claude/b", 2, True), ("old", 40, False)]), [("claude/a", 2)])

    def test_better_only_when_every_machine_says_so(self):
        v = compare.verdict
        self.assertEqual(v("processor", [2.0, 2.1, 2.2], [0.5, 0.6, 0.7]), "better")
        self.assertEqual(v("processor", [0.5, 0.6, 0.7], [2.0, 2.1, 2.2]), "WORSE")
        self.assertEqual(v("processor", [2.0, 2.1, 0.7], [0.5, 0.6, 0.8]), "can't tell")
        self.assertEqual(v("memory MB", [22.0, 22.1, 22.2], [21.8, 21.9, 21.7]), "no difference that matters")
        self.assertIn("needs three", v("memory MB", [22.0], [11.0]))


if __name__ == "__main__":
    unittest.main()
