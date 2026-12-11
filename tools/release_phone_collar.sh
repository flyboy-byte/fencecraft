#!/bin/sh
# Build the phone collar (app/android), sign it with the owner's developer key (the drag-tree key, cert ff739cf5...,
# owner's choice 2026-12-11) and print the APK path. The keystore and its password stay on the owner's laptop:
# KS (default ~/@flyboybyte__drag-tree.jks), KS_ALIAS; the password from ~/.config/fencecraft/sign.env
# (KS_PASS=...), else asked for at the prompt.
# Then: gh release create phone-collar-vX.Y.Z <apk> ... (see app/android/README.md).
set -eu
root=$(cd "$(dirname "$0")/.." && pwd)
: "${KS:=$HOME/@flyboybyte__drag-tree.jks}"
: "${KS_ALIAS:=e2f4affc23a7141f202d26f6d9f2d4d0}"
# The password can live in a private file outside the repo, so the script (or an agent) runs it without seeing it.
sign_env="$HOME/.config/fencecraft/sign.env"
[ -z "${KS_PASS:-}" ] && [ -r "$sign_env" ] && . "$sign_env"
if [ -z "${KS_PASS:-}" ]; then  # asked for, never echoed or stored
  printf 'Keystore password: ' >&2; stty -echo; read -r KS_PASS; stty echo; echo >&2
fi
export KS_PASS
bt=$(ls -d "$HOME"/Android/Sdk/build-tools/* | sort -V | tail -1)
cd "$root/app/android"
JAVA_HOME=${JAVA_HOME:-/usr/lib/jvm/java-21-openjdk} ./gradlew -q clean assembleRelease
ver=$(sed -n 's/.*versionName = "\(.*\)".*/\1/p' app/build.gradle.kts)
out="$root/runs/apk/fencecraft-phone-collar-$ver.apk"
mkdir -p "$(dirname "$out")"
"$bt/apksigner" sign --ks "$KS" --ks-key-alias "$KS_ALIAS" --ks-pass env:KS_PASS --key-pass env:KS_PASS \
  --out "$out" app/build/outputs/apk/release/app-release-unsigned.apk
rm -f "$out.idsig"
"$bt/apksigner" verify --print-certs "$out" | grep -m1 "SHA-256"
echo "$out"
