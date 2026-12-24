# Handoff (read this first)

- **Step:** 1 of 3 (LinkMeter and TikLive, nightly).
- **Work branch:** `claude/step1`. `main` runs the nightly schedule; merge there only what has been tested.
- **Done:** repository, rules and decisions, before any code.
- **In progress:** the runner (`lab/`), LinkMeter's recipe and stand-in.
- **Exact next step:** offline tests for the runner, then the proof in RULES.md (three runs of v0.2.343, three of v0.2.345).
- **Files touched:** README, RULES, DECISIONS, CLAUDE, HANDOFF.
- **How to test:** `python3 -m unittest discover -s tests`.
- **How to undo or stop the lab:** disable the workflow `nightly` in the Actions tab. Nothing else depends on it.
- **Open:** the repository has to be switched to public by the owner (free test machines are for public repositories).
