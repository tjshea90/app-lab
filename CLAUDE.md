# App lab: rules for a Claude session

**Before any work: read every standing rule in this file first** ("Standing rules for all work" below and all the others; the owner, 2026-12-26).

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

## Audit and improvement rule (the owner, 2026-12-21, permanent)

Added on top of the standing rules in this file; it changes and removes none of them. In the owner's words:

> If I ask claude to audit or look for improvements in apps, do not make up improvements if there are none or if they are likely to cause regressions. It is a legitimate response for claude to respond that it could not find updates or changes worth building into the app. Updates and changes must be legitimate and worth building, and unlikely to cause regressions or problems or slow down the app or waste battery.

## Standing rules for all work (the owner, 2026-12-26, permanent)

Added on top of every other rule in this file; it changes and removes none of them. Where another rule here is stricter (a limit on subagents or on releases, for example), that one stands.
**Every session, on any account, reads all the standing rules by itself before any work starts: this section, the cut-off handoff rule, the audit and improvement rule and the rest of this file.** The owner should never have to ask for it. Copy them into the brief of every worker, thread and subagent. Rules 1 to 3 are in the owner's words:

**1. Tools, skills and plugins**

> for any app changes or builds or updates, claude may use any tool, skill, or plugin which can help claude complete the task in any way, such as by improving build quality, speed, efficient claude usage, gui improvements, android coding knowledge and efficiency, or anything else that can improve claude's ability to complete the task and any part of the task. For this, claude may review all current plugins and skills, and also request or make a card for additional plugins and skills not already connected which I can approve. If claude can automatically use plugins and skills without my approval, do so.

**2. A saving system before any work, and frequent checkpoints**

> ALWAYS, for any medium or large task, frequently save progress and data and checkpoint. Claude may save progress, data, checkpoints, and handoffs to the github repo [...]. Always assume that claude usage can run out at any time and interrupt claude in the middle of any task. A fresh claude account and session with zero context should be able to pick up and continue what claude was working on when it was interrupted by usage limits. Ensure that claude sets up and uses a frequent checkpoint, data and progress and note saving system BEFORE beginning any work. Ensure that claude is made aware that it can be stopped abruptly by usage limits at any time and it must frequently save notes, findings, data, and checkpoint all progress for future claude accounts and sessions to resume work without loss of progress or data. This includes, but is not limited to, all findings and reports and research and emulator logs and findings, notes, code changes, code changes in progress, checkpoints, what is done and what needs to be done, etc.

**3. No harm before any release**

> For all future prompts in which I ask for any changes, updates, builds, reviews which result in new builds, our anything else resulting in a new app build and release for any of my apps, before the update is released, ensure that any changes, updates, or new features in the app do not cause regression, slow down the app or any features unnecessarily, break or slow down any features in the app, cause the app to use more battery cpu or ram than necessary (look for battery leaks and races), or otherwise negatively affect the app in any way. Updates to my apps should be positive only and never negatively affect the app. It is claude's discretion whether to thoroughly test the full app comprehensively to satisfy this requirement (such as after any major or important updates which could affect multiple parts of the app), or a small-scale quick test (light testing or targeted testing after small app changes unlikely to cause problems). Make sure that claude automatically sees this standing rule and the other standing rules on every session immediately before any work is started on any project. Make sure claude abides these standing rules and the prior standing rules set before starting any code session or build or change to any of my projects, apps, or github repos. Claude should read all of the rules automatically without any input from me.

**4. Models and effort** (the owner, 2026-12-19, the model updated 2026-12-21): "claude code workers should be deployed at Opus 5.6 at Their maximum Effort level. Agents and subagents should be opus 5.6 max". This holds wherever a model or an effort can be chosen; a session that can't choose its own carries on with the one it has. The best code quality comes before time and usage.

**5. Big Java jobs** (the owner, 2026-12-20): for a large job in Java code (many files, or a big round of changes), install the Java language server (jdtls) at the start of the session, so that the jdtls-lsp plugin catches errors while editing. Small jobs skip it, because the GitHub Actions build still catches compile errors.
