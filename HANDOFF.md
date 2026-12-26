# Handoff (read this first)

Written 2026-12-26 06:45Z for a session that has only GitHub and none of the conversations.

**In one paragraph:** the lab is finished as far as it was ordered, and it runs by itself. Every night GitHub tests the newest releases of LinkMeter, TikLive, Kestrel, Swoop and yt-lite
on simulated devices (`.github/workflows/lab.yml`), without any AI, and puts the results on the branch `results`. The owner reads them on a private page that is made elsewhere; how that part
works is private and written down in the owner's private repository, in its folder `tools/applab/` (only a session with the owner's own GitHub access finds it). An AI session that is started
once a week follows `IMPROVE.md`. What the owner asked for and decided, in the owner's words with dates: `DECISIONS.md`. What counts as a fault: `RULES.md`.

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
- **First night that started by itself:** run 51803204238, 2026-12-25: seven tests, seven green (LinkMeter 0.2.357 and TikLive 1.0.61 on phone and tablet, Swoop 0.7.0-alpha41, and
  Kestrel alpha171 and yt-lite m37 with all switches on). **GitHub started it 7.5 hours late** (planned 07:23Z, started 14:56Z).
- **The weekly start of the improvement runs** is set up outside GitHub, in the owner's assistant (Mondays, 1:19 PM Eastern, first on 2026-12-28). If it is ever lost, make it again with
  the prompt in `IMPROVE.md`, section 10.
- **Late starts are no single case:** on 2026-12-26 the start planned for 07:23Z had not come by 10:41Z either. Start times: `gh api 'repos/OWNER/app-lab/actions/runs?event=schedule'`.
- **Exact next step:** nothing has to be done for the lab to go on. The owner was asked whether the start should move to about 01:00Z (8 PM Eastern, the `cron` line in `lab.yml`), so that even
  a start 8 hours late is done before the owner's morning page. Do it only after their yes. That is all that is known to be open.
- **The plan's test of this step:** over 14 nights, from 2026-12-25, at least 10 complete rounds and at most one false red.
- **Steps 2 and 3 of the plan** (a 60 minute watch, comparisons of experiments) are not started and need the owner's word.
- **Files touched:** everything here is new. `lab/run.py` runs one test, `lab/parse.py` reads Android's output, `lab/judge.py` decides,
  `lab/plan.py` picks what to test, `lab/save.py` stores it.
- **To start a run:** `gh api -X POST repos/OWNER/app-lab/actions/workflows/lab.yml/dispatches -f ref=main -f 'inputs[app]=LinkMeter' -f 'inputs[old]=0.2.351' -f 'inputs[new]=0.2.353'`.
- **How to test:** `python3 -m unittest discover -s tests`.
- **How to see results:** `git fetch origin results`; `results/APP/VERSION/PART.N.json` (nightly), `last-run.json` (the last night), `improve.json` (improvement runs and ideas),
  `byhand/RUN-ID/` (runs started by hand, with logs and pictures). `python3 -m lab.turn` prints the state of the four apps, `python3 -m lab.compare --runs APP` the runs by hand.
- **How to resume:** clone, read `CLAUDE.md`, this file, `RULES.md`, `DECISIONS.md`; work on a branch `claude/...`; push after every finished step. No unfinished work is left: `claude/step1`
  equals `main`.
- **How to undo or stop the lab:** disable the workflow `lab` in the Actions tab. To stop only the automatic improvement runs: a file `improve/STOP` on `main`. Nothing else depends on it.
- **Public since 2026-12-24 20:00Z** (the owner switched it), so test machines are free. Everything here, history and logs included, can be read by anyone.
