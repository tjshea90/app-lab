# App lab: rules for a Claude session

Read `HANDOFF.md`, `RULES.md` and `DECISIONS.md` before any work.

- **This repository is public, its history and run logs too.** Only made-up test data, and nothing private: no
  account, key, token or address, nothing about the owner as a person or their other projects. If something like that would be needed here, stop and ask.
- **Start nothing on your own.** The nightly run needs no Claude. Look at a finding only when the owner asks for it. **One exception, the owner's own
  order (DECISIONS.md, 19:56Z):** a session that was started for the automatic improvement run follows `IMPROVE.md`, for the four apps named there.
- **The lab never changes an app.** A fault in an app is reported; it is fixed in that app's own repository, on the owner's word or
  in an automatic improvement run.
- **Never bend a rule to a result.** Limits and fault steps in RULES.md change only with a dated reason in DECISIONS.md, before
  the run that uses them.
- A step that no longer fits an app is "test out of date" (grey), never a broken app. If one app's test needs repair more than
  twice a month, make the test simpler.
- **Adding an app** is one recipe in `recipes/`, and a stand-in in `partners/` only if it needs one. The runner stays the same.
- **After any change to `lab/` (but `note.py`, `turn.py` and `compare.py`, which take no part in a test), `partners/` or LinkMeter's recipe:** the proof in RULES.md again (six runs, about 15 minutes) before the change goes to `main`.
- Python 3 standard library only; the stand-ins are plain Java without libraries. `python3 -m unittest discover -s tests` must
  pass before a push; the tests use recorded device output and need no device.
- The lab may reject an idea or nominate one. It never proves that an app got faster.
- Subagents, reviewers and workers: the best model at its highest effort. A fresh reviewer who did not write the code goes over
  changes to the runner or the rules, and each finding is checked in the code before it is fixed.

## Cut-off handoff rule (the owner, 2026-12-20, permanent)

Any session can be cut off by a usage limit at any moment, and the next one may be a different Claude account that has nothing
but this repository. So:
- **Before any work:** read `CLAUDE.md` and `HANDOFF.md`.
- **During work:** work on a branch `claude/...`, commit and push after every finished step, never only at the end.
- **Keep `HANDOFF.md` current at every push:** what is done, what is in progress, the exact next step, the files touched, how to
  test, how to undo and how to resume.
