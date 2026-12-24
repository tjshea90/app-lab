"""Talks to the one simulated device. A device that stops answering raises DeviceFailed, which makes a run grey, never red."""
import subprocess
import time


class DeviceFailed(Exception):
    """The simulated device or the connection to it broke: nothing is known about the app."""


class StepFailed(Exception):
    """A step of the test did not find what it needs: the test is out of date, nothing is said about the app."""


GONE = ("error: device offline", "error: no devices", "no devices/emulators found", "error: closed", "device not found",
        "error: device unauthorized", "error: protocol fault", "device still authorizing")


class Adb:
    def __init__(self, log=None, record=None):
        self.log = log or (lambda s: None)
        self.record = record  # a file that keeps what the device said, word for word: the recorded output of the offline tests, and for finding mistakes

    def raw(self, args, t=60, data=None):
        """(return code, output) of one adb command; -1 when it did not end in time."""
        try:
            r = subprocess.run(["adb"] + args, input=data, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=t)
            return r.returncode, r.stdout.decode("utf-8", "replace").replace("\r\n", "\n")
        except subprocess.TimeoutExpired as e:
            return -1, (e.stdout or b"").decode("utf-8", "replace") + "\n(no end within %d s)" % t

    def run(self, args, t=60, data=None):
        for attempt in (1, 2, 3):
            code, out = self.raw(args, t, data)
            if code == 0 or not any(g in out for g in GONE):
                return code, out
            self.log("adb %s: %s (try %d)" % (args[0], out.strip()[-120:], attempt))
            self.raw(["wait-for-device"], 60)
            time.sleep(2)
        raise DeviceFailed("the simulated device stopped answering: " + out.strip()[-200:])

    def sh(self, cmd, t=60):
        """What a shell command on the device prints. A command that never ends is a device that failed."""
        code, out = self.run(["shell", cmd], t)
        if code == -1:
            code, out2 = self.run(["shell", "echo alive"], 20)
            if "alive" not in out2:
                raise DeviceFailed("the simulated device no longer answers")
            self.log("no end within %d s: %s" % (t, cmd[:120]))
        if self.record and not cmd.startswith(("logcat", "cat " + "/data/data")):
            self.record.write("$ %s\n%s\n" % (cmd[:300], out if len(out) < 5000 else out[:4000] + "\n[... %d more letters ...]\n" % (len(out) - 4000)))
            self.record.flush()
        return out

    def prop(self, name):
        return self.sh("getprop " + name).strip()

    def push(self, src, dst):
        code, out = self.run(["push", src, dst], 120)
        if code != 0:
            raise DeviceFailed("could not copy %s to the device: %s" % (src, out.strip()[-200:]))

    def install(self, apk):
        """adb's own words. The caller decides what a refusal means (judge.install_verdict)."""
        code, out = self.run(["install", "-r", "-g", apk], 300)
        return out.strip()

    def shot(self, path):
        try:
            r = subprocess.run(["adb", "exec-out", "screencap", "-p"], stdout=subprocess.PIPE, timeout=60)
            with open(path, "wb") as f:
                f.write(r.stdout)
        except (subprocess.TimeoutExpired, OSError):
            pass  # a picture is only a help for the reader
