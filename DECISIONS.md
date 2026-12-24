# Decisions

- **2026-12-24, the owner:** "Start step 1 of the lab app. I agree with all 5 suggestions". For this repository that means:
  simulated devices run on GitHub; this one public repository holds the lab and its results; a problem is shown only on the
  owner's results page, with no message; no AI session starts on a finding by itself (**changed the same day for four apps, below**).
- **2026-12-24 19:56Z, the owner:** "I want the app lab to emulate and test kestrel, swoop, yt lite, and linkmeter automatically
  without me asking and find ways to improve the apps, such as by speed, functionality, gui, features , etc. Then automatically
  build updates that claude is confident improve the app and do not cause regression or unnecessary speed drops or break anything
  in the app". So for Kestrel, Swoop, yt-lite and LinkMeter a scheduled Claude run may look for improvements and build updates by
  itself, under a rulebook in this repository (not written yet; nothing runs by itself until it exists and has had a trial). TikLive stays as agreed:
  checked every night, not improved automatically. The nightly check itself still runs without any AI. All of it only if the lab
  passes its proof first.
- **2026-12-24:** step 1 is LinkMeter and TikLive only. Other apps, settings profiles, a 60 minute watch and comparisons are
  steps 2 and 3 and need the owner's word.
- **2026-12-24:** the rules in RULES.md were written and pushed before the first run.
- **2026-12-24:** the phone is Android 17, the tablet Android 10 with 2 GB in low-memory mode, 600 by 1024 at 170 dpi, font 1.2,
  because those are the devices the apps are used on.
- **2026-12-24:** the stand-in partner runs inside the simulated device, on addresses that exist only there. Nothing depends on the
  internet, and a reset arrives as a real reset.
