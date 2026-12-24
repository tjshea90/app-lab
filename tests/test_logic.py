"""The lab's own logic, without a device."""
import copy
import json
import os
import tempfile
import unittest

from lab import judge, parse, plan, save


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
        b = look(1030, {5: ("app", 400, 1, {5: ("main", 100, 1), 9: ("w", 100, 50)})})
        c = look(1300, {5: ("app", 3100, 1, {5: ("main", 100, 1)})})
        r = parse.cpu([a, b, c])
        self.assertEqual(r["total_ms"], 30000)
        self.assertEqual(r["threads"][parse.ENDED] + r["threads"]["w"], 30000)

    def test_a_process_that_starts_again_counts_from_zero(self):
        a = look(1000, {5: ("app", 5000, 1, {5: ("main", 5000, 1)})})
        b = look(1300, {8: ("app", 700, 900, {8: ("main", 700, 900)})})
        r = parse.cpu([a, b])
        self.assertEqual((r["total_ms"], r["started_during"]), (7000, 1))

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
            todo = plan.tonight(d, "LinkMeter", lambda repo: self.REL)
            self.assertEqual({(t["old"], t["new"], t["role"]) for t in todo}, {("0.2.351", "0.2.353", "phone"), ("0.2.351", "0.2.353", "tablet")})
            kept = save.save(todo[:1], d, d, "nightly")  # no result file at all: the device failed
            self.assertEqual(kept[0]["status"], "grey")
            self.assertEqual(len(plan.tonight(d, "LinkMeter", lambda repo: self.REL)), 2)
            for _ in range(2):
                save.save(todo[:1], d, d, "nightly")
            self.assertEqual(len(plan.tonight(d, "LinkMeter", lambda repo: self.REL)), 1)  # three grey nights are enough

    def test_a_result_ends_it(self):
        with tempfile.TemporaryDirectory() as d:
            todo = plan.tonight(d, "LinkMeter", lambda repo: self.REL)
            os.makedirs(os.path.join(d, "result-" + todo[0]["id"]))
            with open(os.path.join(d, "result-" + todo[0]["id"], "result.json"), "w") as f:
                json.dump(dict(run(new=todo[0]["new"]), status="green", reasons=[]), f)
            save.save(todo[:1], d, d, "nightly")
            left = plan.tonight(d, "LinkMeter", lambda repo: self.REL)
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
                self.assertIn(role["device"], ("phone", "tablet"))
                self.assertTrue(role["watches"])
                for name, key in role["keep"]:
                    self.assertIsNotNone(parse.pref(role["data"][name], key), key)


if __name__ == "__main__":
    unittest.main()
