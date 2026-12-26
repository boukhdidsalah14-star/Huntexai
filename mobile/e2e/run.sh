#!/usr/bin/env bash
# Installs the built APK on the emulator, walks the main screens and keeps a screenshot of each.
set -x
mkdir -p "$GITHUB_WORKSPACE/shots"
adb install -r "$GITHUB_WORKSPACE/apk/app-release.apk"
cd "$GITHUB_WORKSPACE/shots"
status=0
"$HOME/.maestro/bin/maestro" test "$GITHUB_WORKSPACE/mobile/e2e/screens.yaml" || status=$?
find "$HOME/.maestro/tests" -name '*.png' -exec cp -n {} . \;
adb exec-out screencap -p > final-state.png
adb logcat -d | grep -E 'ReactNativeJS|FATAL EXCEPTION|AndroidRuntime' | tail -200 > app-log.txt
exit $status
