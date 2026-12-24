# Handoff (read this first)

- **Step:** 1 of 3 (LinkMeter and TikLive, nightly), then the owner's wider ask of 2026-12-24 19:56Z (DECISIONS.md): Kestrel, Swoop and
  yt-lite in the nightly check, and a rulebook for automatic improvements to four apps. In that order; the proof comes first.
- **Work branch:** `claude/step1`. `main` runs the nightly schedule; merge there only what has been tested.
- **Done:** rules and decisions (before any code); runner, planner, workflows; LinkMeter and TikLive recipes and stand-ins; offline tests.
- **In progress:** first trial on GitHub (workflow `lab`, run by hand: LinkMeter 0.2.351 to 0.2.353, both parts), to repair the runner itself.
- **Exact next step:** read the trial's logs, repair what is wrong in the runner, then the proof in RULES.md (three runs of v0.2.343, three
  of v0.2.345, phone part), then the TikLive trial and the baseline.
- **Files touched:** everything here is new. `lab/run.py` runs one test, `lab/parse.py` reads Android's output, `lab/judge.py` decides,
  `lab/plan.py` picks what to test, `lab/save.py` stores it.
- **To start a run:** `gh api -X POST repos/OWNER/app-lab/actions/workflows/lab.yml/dispatches -f ref=claude/step1 -f 'inputs[app]=LinkMeter' -f 'inputs[old]=0.2.351' -f 'inputs[new]=0.2.353'`.
- **How to test:** `python3 -m unittest discover -s tests`.
- **How to undo or stop the lab:** disable the workflow `nightly` in the Actions tab. Nothing else depends on it.
- **Open:** the repository has to be switched to public by the owner (free test machines are for public repositories).
