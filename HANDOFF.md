# Handoff (read this first)

- **Step:** 1 of 3 (LinkMeter and TikLive, nightly), then the owner's wider ask of 2026-12-24 19:56Z (DECISIONS.md): Kestrel, Swoop and
  yt-lite in the nightly check, and a rulebook for automatic improvements to four apps. In that order; the proof comes first.
- **`main` runs the nightly schedule** (07:23 UTC). Work on a branch `claude/...`; merge only what has been tested (CLAUDE.md: the proof again).
- **Done:** rules and decisions (before any code); runner, planner, workflows; five recipes (LinkMeter, TikLive, Swoop, yt-lite, Kestrel) and three
  stand-ins; offline tests; the rulebook for automatic improvement runs (`IMPROVE.md`).
- **The proof passed twice** (DECISIONS.md, 20:23Z and, after the repairs, 21:20Z): v0.2.343 red 3 of 3 (99 % of a core), v0.2.345 green 3 of 3 (0.00 %).
  Three faults made on purpose were all found.
- **Separate review done** (docs/REVIEW_2026-12-24.md): 15 findings, all repaired.
- **Kestrel's and yt-lite's releases hold only ARM code.** They run on Google's Android 11 image that translates it; no other machine is needed.
- **First full round in nightly mode** (run 51669558124, 21:52Z): LinkMeter 0.2.353 and TikLive 1.0.52 (phone and tablet), Kestrel 0.3.0-alpha171, Swoop
  0.7.0-alpha40 and yt-lite m37: seven tests, seven green, no findings. (Results from before the review's repairs: `before-review/` on the branch `results`.)
- **First complete improvement run** (LinkMeter, `improve.json` on the branch `results`): a fresh session followed `IMPROVE.md` from the start, found and repaired one
  fault, measured it here (51671177882 against 51671197306), one fresh reviewer, release. What it showed to be missing in the rulebook and the tools is repaired.
- **Exact next step:** nothing is open here. The schedule for the automatic improvement runs is set up by the owner's main chat (IMPROVE.md, section 10).
- **Steps 2 and 3 of the plan** (a 60 minute watch, comparisons of experiments) are not started and need the owner's word.
- **Files touched:** everything here is new. `lab/run.py` runs one test, `lab/parse.py` reads Android's output, `lab/judge.py` decides,
  `lab/plan.py` picks what to test, `lab/save.py` stores it.
- **To start a run:** `gh api -X POST repos/OWNER/app-lab/actions/workflows/lab.yml/dispatches -f ref=main -f 'inputs[app]=LinkMeter' -f 'inputs[old]=0.2.351' -f 'inputs[new]=0.2.353'`.
- **How to test:** `python3 -m unittest discover -s tests`.
- **How to undo or stop the lab:** disable the workflow `lab` in the Actions tab. To stop only the automatic improvement runs: a file `improve/STOP` on `main`. Nothing else depends on it.
- **Public since 2026-12-24 20:00Z** (the owner switched it), so test machines are free. Everything here, history and logs included, can be read by anyone.
