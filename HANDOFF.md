# Handoff (read this first)

- **Step:** 1 of 3 (LinkMeter and TikLive, nightly), then the owner's wider ask of 2026-12-24 19:56Z (DECISIONS.md): Kestrel, Swoop and
  yt-lite in the nightly check, and a rulebook for automatic improvements to four apps. In that order; the proof comes first.
- **Work branch:** `claude/step1`. `main` runs the nightly schedule; merge there only what has been tested.
- **Done:** rules and decisions (before any code); runner, planner, workflows; LinkMeter and TikLive recipes and stand-ins; offline tests.
- **First trial (run 51656490781, 2026-12-24):** phone part green, every step worked, 29 of 29 broken connections made. Tablet part grey: the
  last 6 of 28 cases failed (the ones where a device leaves data unread), so its stand-in needs repair. Results on branch `results`, `byhand/`.
- **In progress:** the proof in RULES.md, phone part: v0.2.343 three times and v0.2.345 three times, started from the commit that holds this
  line. Its verdict is written here and in DECISIONS.md when all six are in, whatever it is.
- **Exact next step:** read the six results (branch `results`, `byhand/<run>/`), judge them by RULES.md, write the verdict down. Then repair the
  tablet stand-in, TikLive trial, baseline.
- **Files touched:** everything here is new. `lab/run.py` runs one test, `lab/parse.py` reads Android's output, `lab/judge.py` decides,
  `lab/plan.py` picks what to test, `lab/save.py` stores it.
- **To start a run:** `gh api -X POST repos/OWNER/app-lab/actions/workflows/lab.yml/dispatches -f ref=claude/step1 -f 'inputs[app]=LinkMeter' -f 'inputs[old]=0.2.351' -f 'inputs[new]=0.2.353'`.
- **How to test:** `python3 -m unittest discover -s tests`.
- **How to undo or stop the lab:** disable the workflow `nightly` in the Actions tab. Nothing else depends on it.
- **Public since 2026-12-24 20:00Z** (the owner switched it), so test machines are free. Everything here, history and logs included, can be read by anyone.
