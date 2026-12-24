#!/usr/bin/env bash
# Starts one simulated device on a GitHub machine and waits until Android is up.   lab/device.sh phone|tablet|tablet-arm
#   phone:  Android 17 (16 if there is no image), 540x1170 at 225 dpi (a 1080x2340 phone at half size), 4 GB
#   tablet-arm: like tablet, but Android 11 (the oldest image of Google's that also runs apps built only for ARM processors, by translating them: slowly)
#   tablet: Android 10, 600x1024 at 170 dpi, 2 GB, low-memory mode with a small app heap
# Ends with 1 when no device comes up; the test is then "device failed", never a fault of the app.
set -uo pipefail
KIND=$1
export ANDROID_AVD_HOME="${ANDROID_AVD_HOME:-$HOME/avd}"; mkdir -p "$ANDROID_AVD_HOME" w
SM=$(ls "$ANDROID_HOME"/cmdline-tools/*/bin/sdkmanager | sort -V | tail -1)
ADB="$ANDROID_HOME/platform-tools/adb"
say() { echo "device: $*"; }

CPU=x86_64; FLAVOR='(google_apis|default)'
case "$KIND" in
  phone)  APIS="37 36"; SIZE=540x1170; DPI=225; RAM=4096 ;;
  tablet) APIS="29"; SIZE=600x1024; DPI=170; RAM=2048 ;;
  tablet-arm) APIS="30"; SIZE=600x1024; DPI=170; RAM=2048; CPU=x86; FLAVOR=google_apis ;;
  *) echo "phone, tablet or tablet-arm"; exit 2 ;;
esac

echo 'KERNEL=="kvm", GROUP="kvm", MODE="0666", OPTIONS+="static_node=kvm"' | sudo tee /etc/udev/rules.d/99-kvm.rules > /dev/null
sudo udevadm control --reload-rules; sudo udevadm trigger --name-match=kvm; sleep 1
[ -w /dev/kvm ] || say "no processor support for simulated devices here: very slow"

LIST=$("$SM" --list 2>/dev/null | awk '{print $1}')
IMG=""
for api in $APIS; do
  IMG=$(grep -E "^system-images;android-$api(\.[0-9]+)?;$FLAVOR;$CPU\$" <<< "$LIST" | sort -V | tail -1)
  [ -n "$IMG" ] && break
done
[ -n "$IMG" ] || { say "no system image for Android API $APIS"; exit 1; }
say "image $IMG"
for try in 1 2 3; do
  (yes || true) | timeout 600 "$SM" --install emulator platform-tools "$IMG" > w/sdk.log 2>&1 && break
  say "download failed (try $try)"; sleep 10
done
echo no | "$(dirname "$SM")/avdmanager" create avd -n lab -k "$IMG" --force > w/avd.log 2>&1 || { tail -5 w/avd.log; exit 1; }
printf '%s\n' "disk.dataPartition.size=4G" "hw.keyboard=yes" "hw.mainKeys=no" >> "$ANDROID_AVD_HOME/lab.avd/config.ini"
echo "$ANDROID_HOME/platform-tools" >> "${GITHUB_PATH:-/dev/null}"

CORES=$(nproc); [ "$CORES" -gt 4 ] && CORES=4
nohup "$ANDROID_HOME/emulator/emulator" -avd lab -skin $SIZE -dpi-device $DPI -no-window -no-audio -no-boot-anim -no-snapshot -no-metrics \
  -gpu swiftshader_indirect -memory $RAM -cores "$CORES" > w/emulator.log 2>&1 < /dev/null &

up() { # up SECONDS: waits for the end of Android's start
  local end=$(( $(date +%s) + $1 ))
  until [ "$(timeout 5 "$ADB" shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" = 1 ]; do
    [ "$(date +%s)" -lt "$end" ] || { say "Android did not start within $1 s"; tail -20 w/emulator.log; return 1; }
    sleep 3
  done
}
up 420 || exit 1
for i in 1 2 3; do timeout 60 "$ADB" root; sleep 3; timeout 60 "$ADB" wait-for-device; [ "$(timeout 10 "$ADB" shell id -u | tr -d '\r')" = 0 ] && break; done
if [ "$KIND" != phone ]; then
  timeout 60 "$ADB" shell 'setprop ro.config.low_ram true; setprop dalvik.vm.heapgrowthlimit 128m; setprop dalvik.vm.heapsize 256m; stop; setprop sys.boot_completed 0; start'
  up 300 || exit 1
  [ "$(timeout 10 "$ADB" shell getprop ro.config.low_ram | tr -d '\r')" = true ] || say "low-memory mode did not take"
fi
sleep 15
say "up: Android $(timeout 10 "$ADB" shell getprop ro.build.version.release | tr -d '\r'), runs code for $(timeout 10 "$ADB" shell getprop ro.product.cpu.abilist | tr -d '\r'), $(timeout 10 "$ADB" shell wm size | tr -d '\r' | tail -1), $CORES cores, $RAM MB"
