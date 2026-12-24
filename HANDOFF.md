# Handoff (read this first)

- **Step:** 1 of 3 (LinkMeter and TikLive, nightly), then the owner's wider ask of 2026-12-24 19:56Z (DECISIONS.md): Kestrel, Swoop and
  yt-lite in the nightly check, and a rulebook for automatic improvements to four apps. In that order; the proof comes first.
- **Work branch:** `claude/step1`. `main` runs the nightly schedule; merge there only what has been tested.
- **Done:** rules and decisions (before any code); runner, planner, workflows; LinkMeter and TikLive recipes and stand-ins; offline tests.
- **First trial (run 51656490781, 2026-12-24):** phone part green, every step worked, 29 of 29 broken connections made. Tablet part grey: the
  last 6 of 28 cases failed (the ones where a device leaves data unread), so its stand-in needs repair. Results on branch `results`, `byhand/`.
- **The proof passed** (DECISIONS.md, 2026-12-24 20:23Z): v0.2.343 red 3 of 3 (99 % of a core), v0.2.345 green 3 of 3 (0.00 %).
- **TikLive's first trial (run 51658964064) worked:** both parts green, 1.0.51 to 1.0.52.
- **In progress:** LinkMeter's tablet part again with the repaired stand-in (run 51658961113); first trials of Swoop, and of yt-lite and Kestrel on
  the ARM-translating Android 11 device (the one-time try).
- **Exact next step:** read those trials, repair, then the baseline (workflow `lab` with no app: the nightly mode), then the nightly schedule on
  `main`. After any change to `lab/` or `partners/`: the proof again before `main`.
- **Files touched:** everything here is new. `lab/run.py` runs one test, `lab/parse.py` reads Android's output, `lab/judge.py` decides,
  `lab/plan.py` picks what to test, `lab/save.py` stores it.
- **To start a run:** `gh api -X POST repos/OWNER/app-lab/actions/workflows/lab.yml/dispatches -f ref=claude/step1 -f 'inputs[app]=LinkMeter' -f 'inputs[old]=0.2.351' -f 'inputs[new]=0.2.353'`.
- **How to test:** `python3 -m unittest discover -s tests`.
- **How to undo or stop the lab:** disable the workflow `nightly` in the Actions tab. Nothing else depends on it.
- **Public since 2026-12-24 20:00Z** (the owner switched it), so test machines are free. Everything here, history and logs included, can be read by anyone.
