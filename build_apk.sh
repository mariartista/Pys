#!/usr/bin/env bash
# PyS — build Android APK with Flet (run on Linux with Flutter + Android SDK).
# Output: build/apk/app-release.apk
set -e
cd "$(dirname "$0")"

# --- sandbox Gradle lessons (do not remove) ---
export GRADLE_USER_HOME="${GRADLE_USER_HOME:-$HOME/.gradle}"
export JAVA_TOOL_OPTIONS="${JAVA_TOOL_OPTIONS:--Djava.net.preferIPv4Stack=true}"
export GRADLE_OPTS="${GRADLE_OPTS:--Dorg.gradle.daemon=false -Djava.net.preferIPv4Stack=true}"
export ANDROID_HOME="${ANDROID_HOME:-$HOME/android-sdk}"
export PATH="$HOME/flutter-sdk/flutter/bin:$PATH"

VENV=".venv"
if [ ! -x "$VENV/bin/flet" ]; then
  python3 -m venv "$VENV"
  "$VENV/bin/pip" install -r requirements.txt
fi

"$VENV/bin/flet" build apk \
  --project PyS \
  --product "PyS" \
  --org dev.pys \
  --description "PyS - like Scratch, with Python output"

echo "---- APK(s) ----"
ls -lh build/apk/ 2>/dev/null || ls -lh build/ 2>/dev/null
