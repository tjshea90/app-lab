# App lab

A nightly automatic check of my own Android apps on simulated phones and tablets. It runs on GitHub's machines, with no
person and no AI involved. When an app has a new release, the lab:

1. installs the release before it, fills it with made-up data, and installs the new one over it,
2. checks that the app starts, keeps its data and does not crash,
3. lets a stand-in partner use it and then breaks connections in every ordinary way,
4. leaves the device alone with its screen off and counts how much processor time every thread of the app still uses.

What counts as a problem is fixed in [RULES.md](RULES.md). Results are on the branch `results`, one small file for each run.

For four of the apps an AI session may also build small improvements by itself, in that app's own repository. The rules it has to follow are in
[IMPROVE.md](IMPROVE.md); this lab tests what it builds.

Everything here is made-up test data. A simulator can't judge speed, smoothness, video, battery life or radio links, so
this lab never says that an app got faster.
