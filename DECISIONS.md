# Decisions

- **2026-12-24, the owner:** "Start step 1 of the lab app. I agree with all 5 suggestions". For this repository that means:
  simulated devices run on GitHub; this one public repository holds the lab and its results; a problem is shown only on the
  owner's results page, with no message; no AI session starts on a finding by itself (**changed the same day for four apps, below**).
- **2026-12-24 19:56Z, the owner:** "I want the app lab to emulate and test kestrel, swoop, yt lite, and linkmeter automatically
  without me asking and find ways to improve the apps, such as by speed, functionality, gui, features , etc. Then automatically
  build updates that claude is confident improve the app and do not cause regression or unnecessary speed drops or break anything
  in the app". So for Kestrel, Swoop, yt-lite and LinkMeter a scheduled Claude run may look for improvements and build updates by
  itself, under a rulebook in this repository (`IMPROVE.md`; nothing runs by itself until it has had a trial). TikLive stays as agreed:
  checked every night, not improved automatically. The nightly check itself still runs without any AI. All of it only if the lab
  passes its proof first.
- **2026-12-24:** step 1 is LinkMeter and TikLive only. Other apps, settings profiles, a 60 minute watch and comparisons are
  steps 2 and 3 and need the owner's word.
- **2026-12-24:** the rules in RULES.md were written and pushed before the first run.
- **2026-12-24:** the phone is Android 17, the tablet Android 10 with 2 GB in low-memory mode, 600 by 1024 at 170 dpi, font 1.2,
  because those are the devices the apps are used on.
- **2026-12-24:** the stand-in partner runs inside the simulated device, on addresses that exist only there. Nothing depends on the
  internet, and a reset arrives as a real reset.

## 2026-12-24, 20:20Z: three additions to RULES.md, written before any of them had run

- **"What an app must still be able to do":** needed for apps without a stand-in partner (a keyboard, a browser). The old version goes first
  on the same device, so a test that is out of date can't be mistaken for a fault. Nothing in the existing rules changes.
- **Settings profiles:** from the approved plan (its step 2), now for the four apps the owner named.
- **ARM-only apps:** the plan's one-time try. If the translated device doesn't work, those two apps leave the nightly run again.
- The limit of 3 %, the watch and the proof are unchanged.

## 2026-12-24, 20:18Z: how the owner hears about built updates

Asked "How should I tell you when the lab has built an update?" (each update, weekly summary, page only), the owner answered: "Each update".

- An automatic improvement run ends with **one message for each update it released**: which app and version, what got better and how that was
  shown, what still needs a look on the device, and how to undo it.
- A run that built nothing sends no message; it only goes on the page.
- Faults found by the nightly check stay on the page only (the owner's earlier choice).

## 2026-12-24, 20:23Z: the proof, first time: **passed**

Judged by RULES.md as it stood before the first run; runs 51658794150 and 51658791136, all six from commit 902c8e5, each on its own fresh machine.
Busiest thread of the app's phone side while it lay asleep for 5 minutes, in percent of one processor core (limit 3 %):

| Version | Run 1 | Run 2 | Run 3 | Verdict |
| --- | --- | --- | --- | --- |
| v0.2.343 (known battery fault) | `fast-relay` 99.3 | `fast-relay` 99.3 | `fast-relay` 99.5 | red, red, red |
| v0.2.345 (fault fixed) | 0.00 | 0.00 | 0.00 | green, green, green |

Same 29 broken connections in all six, none failed. The thread the lab names is the one that had the fault. No grey run, nothing was repeated, no
limit was changed. What this shows and what it doesn't: RULES.md, "Known weakness".

## 2026-12-24, 21:05Z: changes to RULES.md after the separate review, pushed before the runs that use them (commit 34f1f00)

The limit of 3 %, the watch, the breaks and the verdict on the two proof versions are unchanged. New or clearer, each because of a finding in
docs/REVIEW_2026-12-24.md:

- **An app that lost a function is red, not "test out of date"**: the version before is asked first on the same device and vouches for the test.
- **An app that quietly ended during its rest is red** (`still`): silence had counted as thrift.
- **Watches with the app in front are only kept, never judged**, as RULES.md always said: one recipe judged them.
- **Updated from the newest version that was not found broken**: otherwise the repair of a broken version could never be tested.
- **The lab's own check**: faults made on purpose, to show that the lab sees more than busy threads.
- Written down as the code already did it: what "did not stay open" means, three grey nights, and a second machine that could not say.

## 2026-12-24, 21:20Z: the proof again after the repairs (commit 34f1f00): **passed**

Runs 51666961226 and 51666964067, six fresh machines, same limit and rules: v0.2.343 red three times (`fast-relay` 99.3, 99.4 and 99.3 % of a core), v0.2.345
green three times (0.00 %). Nothing was repeated.

**The lab's own check**, faults made on purpose in v0.2.353, one machine each: a crash after the update (51666967145), its data taken away (51666970023) and the app
ended before its rest (51666972966) all came out red, each for its own reason. The real crash text is now a test (tests/data/crash-real.txt).

## 2026-12-26, 17:31Z: the nightly test starts at 8 PM

Asked "Should I start the nightly app test at 8 PM Eastern?", the owner answered: "Start it at 8 PM".

- **Why:** GitHub started the first night 7.5 hours late (planned 07:23Z, started 14:56Z) and the second one 7 hours late (14:20Z), so the owner's morning page showed the night before.
- **How:** `cron: '7 20 * * *'` with `timezone: "America/New_York"`, GitHub's own setting for time zones, so it stays 8 PM when the clocks change. Seven minutes past, because
  GitHub names the full hour as its busiest time. 8 PM is never skipped or doubled by a clock change.
- **What it costs:** a release published after the evening's start is tested the next evening.
- **What reads a date, checked one by one:** the results' file names count (`PART.N.json`), they hold no date; which test is due goes by the results stored for a version; the turn of
  the improvement runs and "at work" go by hours in UTC. Two rounds never run at once (the group `lab-nightly` in `lab.yml`), so a round that starts a day late and the next one can't mix.
  Nothing in `lab/` had to change, so the proof (RULES.md) was not needed again.
- **Tried:** GitHub ran the changed file from the branch (51983423458, Swoop alpha41 after alpha40, green). A fresh reviewer tried to break the change and could not; two sentences of the handoff
  were repaired. A real start at the new time had not been seen when this was written.

## 2026-12-26, 21:52Z: three more standing rules

The owner's words are in `CLAUDE.md`, "Standing rules for all work", beside the older ones. The third one, no harm before any release, is now also named where an automatic run releases:
`IMPROVE.md`, sections 1 and 5. The steps there stay as they were. No code, no limit in `RULES.md` and no schedule changed.
