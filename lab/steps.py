"""The fixed actions a recipe may name. A recipe is a list of these, never a program. Each one either finds what it needs or raises StepFailed."""
import re
import time
import xml.etree.ElementTree as ET

from . import parse
from .adb import StepFailed

UI = "/data/local/tmp/lab/ui.xml"


class Steps:
    def __init__(self, run):
        self.r = run
        self.sh = run.sh

    def do(self, step):
        f = getattr(self, "do_" + step[0].replace("-", "_"), None)
        if f is None:
            raise StepFailed("the recipe names a step the runner does not know: " + step[0])
        return f(*step[1:])

    def wait(self, ok, secs, otherwise, every=2):
        end = time.time() + secs
        while True:
            got = ok()
            if got:
                return got
            if time.time() >= end:
                raise StepFailed(otherwise)
            time.sleep(every)

    # ------------------------------------------------------------------------------------------- the network

    def do_port(self, port, secs):
        self.wait(lambda: parse.listening(self.sh("cat /proc/net/tcp /proc/net/tcp6"), port), secs, "the app did not open its port %d" % port)

    def do_interface(self, name, secs):
        self.wait(lambda: re.search(r"^%s\d*\s" % name, self.sh("cat /proc/net/dev | sed 's/^ *//;s/:/ /'"), re.M), secs, "the app did not set up its network \"%s\"" % name)

    # ------------------------------------------------------------------------------------------- the screen

    def nodes(self):
        """What is on the screen: [(text, kind, (left, top, right, bottom))]"""
        s = self.sh("rm -f %s; uiautomator dump %s > /dev/null 2>&1; cat %s" % (UI, UI, UI), 40)
        try:
            root = ET.fromstring(s[s.index("<?xml"):] if "<?xml" in s else s)
        except (ET.ParseError, ValueError):
            return []
        out = []
        for n in root.iter("node"):
            m = re.match(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]", n.get("bounds", ""))
            if m:
                out.append((n.get("text") or n.get("content-desc") or "", n.get("class", ""), tuple(int(x) for x in m.groups())))
        return out

    def find(self, text, kind=""):
        return next((n for n in self.nodes() if text.lower() in n[0].lower() and kind in n[1] and n[2][2] > n[2][0] and n[2][3] > n[2][1]), None)

    def press(self, box):
        self.sh("input tap %d %d" % ((box[0] + box[2]) // 2, (box[1] + box[3]) // 2))

    def do_open(self):
        self.r.open()
        time.sleep(3)
        if not self.r.in_front():
            raise StepFailed("the app did not come to the front")

    def do_sees(self, text, secs):
        self.wait(lambda: self.find(text), secs, "the screen did not show \"%s\"" % text, 1)

    def do_tap(self, text, secs=20):
        self.press(self.wait(lambda: self.find(text), secs, "the screen had no \"%s\" to tap" % text, 1)[2])
        time.sleep(1.5)

    def do_page(self, url, word, secs):
        """Opens an address in the app; the stand-in server's log says when the page itself reported that it had loaded."""
        before = self.said().count(word)
        self.sh("am start -W -a android.intent.action.VIEW -d '%s' %s" % (url, self.r.pkg), 60)
        self.wait(lambda: self.said().count(word) > before, secs, "the page %s did not report that it had loaded" % url)

    def said(self):
        return self.sh("cat /data/local/tmp/lab/partner.log")

    def do_partner_uses_it(self, secs):
        """One round of ordinary use by the stand-in partner (partners/, Breaks.orders): it says "USED ok" or what did not work."""
        before = self.said().count("USED ")
        self.sh("touch /data/local/tmp/lab/use")
        said = self.wait(lambda: [x for x in self.said().splitlines() if x.startswith("USED ")][before:], secs, "the stand-in partner did not finish using the app", 1)
        if said[-1] != "USED ok":
            raise StepFailed("the stand-in partner could not use the app: " + said[-1][13:200])

    # ------------------------------------------------------------------------------------------- a keyboard

    def do_keyboard(self, name):
        self.wait(lambda: name in self.sh("ime list -a -s"), 60, "Android does not list the keyboard " + name)
        self.sh("settings put secure show_ime_with_hard_keyboard 1; ime enable " + name)

        def chosen():
            self.sh("ime set " + name)
            return self.sh("settings get secure default_input_method").strip() == name
        self.wait(chosen, 30, "Android did not take %s as its keyboard" % name)

    def do_types(self, hint, keys):
        """Opens the app, taps its text box, then taps keys on the upper letter row; the letters must arrive in the box."""
        self.r.open()
        time.sleep(3)
        box = None
        for _ in range(8):
            box = self.find(hint, "EditText")
            if box:
                break
            self.sh("input swipe 300 700 300 350 300")
            time.sleep(1)
        if not box:
            raise StepFailed("the screen had no text box \"%s\"" % hint)
        self.press(box[2])
        frame = self.wait(self.keyboard_frame, 20, "the keyboard did not show for a text box", 1)
        left, top, right, bottom = frame
        w, h = right - left, bottom - top
        for i in range(keys):
            self.sh("input tap %d %d" % (left + w * (15 + 10 * (i % 8)) // 100, top + h * 48 // 100))
            time.sleep(0.5)
        time.sleep(1)

        def letters():
            texts = [n[0] for n in self.nodes() if "EditText" in n[1]]
            return next((t for t in texts if t and hint.lower() not in t.lower() and sum(c.isalnum() for c in t) >= keys - 1), None)
        got = self.wait(letters, 10, "the letters tapped on the keyboard did not arrive in the text box", 2)
        self.r.log("typed on the keyboard: %d letters arrived" % len(got))

    def keyboard_frame(self):
        if "mInputShown=true" not in self.sh("dumpsys input_method | grep mInputShown"):
            return None
        for b in re.split(r"\n\s*Window #\d+ ", self.sh("dumpsys window windows")):
            if "InputMethod" in b.split("\n", 1)[0]:
                m = re.search(r"(?:mFrame|frame)=\[(\d+),(\d+)\]\[(\d+),(\d+)\]", b)
                if m:
                    f = tuple(int(x) for x in m.groups())
                    return f if f[3] - f[1] > 100 else None
        return None

    def do_home(self):
        self.r.home()
