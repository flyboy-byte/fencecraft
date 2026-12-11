#!/bin/sh
# Build the phone collar (app/android), sign it with the owner's developer key (the drag-tree key, cert ff739cf5...,
# owner's choice 2026-12-11; disc-tracker and others use it too) and print the APK path. The key stays on the laptop.
# Then: gh release create phone-collar-vX.Y.Z <apk> ... (see app/android/README.md).
set -eu
root=$(cd "$(dirname "$0")/.." && pwd)
# Same signing file as the owner's other apps (disc-tracker's publish-beta.sh): RELEASE_STORE_FILE, RELEASE_KEY_ALIAS,
# RELEASE_STORE_PASSWORD, RELEASE_KEY_PASSWORD. Values are never printed.
PROPS=${SIGNING_PROPS:-$HOME/projects/drag-tree/android/local.properties}
[ -r "$PROPS" ] || { echo "signing file not found: $PROPS" >&2; exit 1; }
prop() { sed -n "s/^$1=//p" "$PROPS" | head -1; }
KS=$(prop RELEASE_STORE_FILE); case $KS in "~"*) KS=$HOME${KS#\~};; esac
KS_ALIAS=$(prop RELEASE_KEY_ALIAS)
KS_PASS=$(prop RELEASE_STORE_PASSWORD); KEY_PASS=$(prop RELEASE_KEY_PASSWORD)
export KS_PASS KEY_PASS
bt=$(ls -d "$HOME"/Android/Sdk/build-tools/* | sort -V | tail -1)
cd "$root/app/android"
JAVA_HOME=${JAVA_HOME:-/usr/lib/jvm/java-21-openjdk} ./gradlew -q clean assembleRelease
ver=$(sed -n 's/.*versionName = "\(.*\)".*/\1/p' app/build.gradle.kts)
out="$root/runs/apk/fencecraft-phone-collar-$ver.apk"
mkdir -p "$(dirname "$out")"
"$bt/apksigner" sign --ks "$KS" --ks-key-alias "$KS_ALIAS" --ks-pass env:KS_PASS --key-pass env:KEY_PASS \
  --out "$out" app/build/outputs/apk/release/app-release-unsigned.apk
rm -f "$out.idsig"
"$bt/apksigner" verify --print-certs "$out" | grep -m1 "SHA-256"
echo "$out"
