# What the lab calls a problem

Written on 2026-12-24, before the first run. A later change needs its own entry in DECISIONS.md with the reason, and never
happens to make a particular run pass or fail.

## The four results

| Result | When |
| --- | --- |
| **red** | The app's process ended through a crash of its own, the update failed, made-up data was lost, the app did not start or stay open, it no longer does something the version before still did on the same device, it stopped doing it while it rested, or it used too much processor time while idle. |
| **amber** | Something to know, not a fault: a freeze, a kill for low memory, an alarm, job, wake lock or permission that the version tested before did not have, clearly more memory, size or log lines, or a red that did not repeat. |
| **grey** | The test itself did not work: the device failed, a step does not even work with the version before, the stand-in partner could not break a connection as planned, or Android's own libraries crashed. Says "test out of date" or "device failed". It never counts against the app. |
| **green** | None of the above. |

Amber is measured against the version tested before, on the same kind of device and Android version: memory 20 % and 10 MB more, app file 20 % and
500 KB more, twice as many log lines and at least 200 more, or a new alarm, job, wake lock or permission. The first test of an app has
nothing to compare with, so it has no such amber.

A run can hold several findings. A red that does not depend on the step that failed stays red. A crash inside Android's own
libraries makes the whole run grey.

**Confirmed:** a red counts only when a second run on a fresh machine is red for the same reason. A red that does not repeat
is stored as amber with the words "seen once". When the second machine could not say (grey), the finding stays open and the version is tested again.

**Three grey nights** for a version are enough: it is then left alone until its recipe or the lab itself changes. The page keeps saying that it could not be tested.

**"Did not stay open"** means that no process of the app was left 12 seconds after it was opened. "No longer does" and "stopped doing it" are the actions named
in its recipe under `does` and `still` (its ports, its network, one round of ordinary use by the stand-in).

**Updated from:** the newest older version that was not found broken, so that the repair of a broken version can be tested too.

## Idle processor use

- **Limit: 3 % of one processor core, for any one thread, over the whole watch.** Threads of the same name count together
  (numbers in a name are ignored), and threads that ended during the watch count together as one.
- The limit is fixed. It is not "worse than the version before", because a fault can be in every version for weeks.
- **The watch:** 5 minutes, device unplugged, screen off, deep sleep (Doze) forced once. The app's own start-up work gets time
  first: 60 seconds, then up to 120 seconds more until the app uses less than 1 second of processor time in 15 seconds. The
  watch then begins whether or not the app has become quiet, so an app that never becomes quiet is measured, not excused.
- An app part that only works while the screen is on (LinkMeter's tablet side) gets a second watch of 2 minutes with the screen
  on, the app in the background and nobody touching the device. Same limit.

- While an app does its real work in front (TikLive playing a made-up live), the watch is only kept, never judged.

## Connection faults (apps that carry other apps' connections)

A full table instead of a hand-picked list. **Who** breaks it: the near side (the device that asked) or the far side (the
server). **How:** closes, resets, closes and resets 2 seconds later, or just goes silent. **When:** while connecting, while the
open connection is quiet, while the breaker's own data is piling up unread, or while it leaves the other side's data unread.
Combinations that can't exist are left out. The side that did not break the connection keeps its end open and does nothing for
the whole watch, like a paused video or an app that has not noticed.

An app that only answers its partner (TikLive's helper) gets the near side's half of the table: before a word is said, after half a
request, and while it waits for the answer. TikLive's player gets a stream that closes, one that is reset and one that falls silent.

## What an app must still be able to do

A recipe can name a few plain actions ("choose this keyboard, tap the text box, tap six keys, the letters arrive"; "open this page, the page
reports that it has loaded"). The **old version does them first**, on the same device, minutes earlier:

- It fails there already: the test is out of date, grey. It never counts against the app.
- It works there and fails with the new version: red, and like every red only confirmed when a second machine shows the same.

## The lab's own check

By hand the runner can be told to do harm on purpose: make the app crash after the update, take its data away, or end it before its rest. Each has to
come out red, for that reason. This shows that the lab sees more than busy threads.

## Settings profiles

An app's on/off switches in a few fixed combinations: its own defaults, all on, all off, and mixes in which every pair of switches meets in
all four ways. A new version is always tested with the defaults first. On nights with nothing new, one more combination of the newest
version is tested for each app, until all are done: first a mix in which a fault was found before, then the one that has waited longest. Same rules, same limits. They look for faults only and never say which setting is better.

## Apps built only for ARM processors

GitHub's machines have another kind of processor. Such an app runs on Google's Android 11 device, which translates the code. That device is
slower and is not the owner's Android 10, so its numbers are only compared with the same device, and a fault found there is worded that way.

## Kept, never judged

Start time and slow frames, old version against new in the same boot. Also memory by type, threads, open files, stored data,
wake-ups, network bytes and app size.

## The proof the lab has to pass first

(Also the lab's own check: whoever changes `lab/` or `partners/` runs it again before the change goes to `main`.)

LinkMeter v0.2.343 has a known battery fault on the phone side; v0.2.345 has it fixed. Three runs of each, every run on its own
fresh machine, with the same runner, recipe and limit (the commit is stored in each result):

- **Passed:** all three runs of v0.2.343 are red for idle processor use, and none of the three runs of v0.2.345 is red.
- **Not passed:** anything else. A grey run is repeated once; two grey runs of one version mean "not passed".

Only the phone side decides, because that is where the fault was seen. The tablet side is run and written down as well.

Known weakness, said in advance: the person who wrote the table of connection faults knew the cause of this fault. The table is
complete rather than picked for that reason, but the proof shows that the lab can catch this kind of fault, not that it would
have been thought of.
