#!/usr/bin/env bash
# Builds the stand-in partners into w/partner.jar, for app_process on the device.
set -euo pipefail
mkdir -p w/classes
javac -proc:none -nowarn -encoding UTF-8 --release 11 -d w/classes partners/src/lab/*.java
D8=$(ls "$ANDROID_HOME"/build-tools/*/d8 | sort -V | tail -1); LIB=$(ls "$ANDROID_HOME"/platforms/android-*/android.jar | sort -V | tail -1)
"$D8" --min-api 29 --lib "$LIB" --output w/partner.jar $(find w/classes -name '*.class')
ls -l w/partner.jar
