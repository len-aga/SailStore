#!/bin/bash
set -eu
cd "$(dirname "$0")"
sdk=${ANDROID_HOME:-$HOME/.cache/cortex-ucos/android-tools}
export JAVA_HOME=${JAVA_HOME:-$sdk/jdk/jdk-17.0.21+9}
export PATH="$JAVA_HOME/bin:$sdk/build-tools-35.0.0/android-15:$PATH"
jar="$sdk/platforms-android-35/android-35/android.jar"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
javac --release 11 -cp "$jar" -d "$tmp" *.java
d8 --min-api 26 --lib "$jar" --output "$tmp" "$tmp"/org/lenaga/sailstore/removal/*.class
cp "$sdk"/build-tools-35.0.0/android-15/{aapt,zipalign} "$tmp"; chmod +x "$tmp"/{aapt,zipalign}; export PATH="$tmp:$PATH"; export LD_LIBRARY_PATH="$sdk/build-tools-35.0.0/android-15/lib64"
aapt package -M AndroidManifest.xml -I "$jar" -F "$tmp/base.apk"
(cd "$tmp"; aapt add base.apk classes.dex)
zipalign -f 4 "$tmp/base.apk" "$tmp/aligned.apk"
apksigner sign --ks "$HOME/.local/share/sailstore-dev/helper.p12" --ks-pass file:"$HOME/.local/share/sailstore-dev/pass" --out ../assets/removal.apk "$tmp/aligned.apk"
apksigner verify ../assets/removal.apk
