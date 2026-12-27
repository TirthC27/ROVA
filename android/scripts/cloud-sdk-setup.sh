#!/usr/bin/env bash
# Android toolchain for Linux cloud sandboxes. See docs/android/CLOUD_SDK_SETUP.md.
# Usage: ROVA_ACCEPT_ANDROID_SDK_LICENSE=yes bash android/scripts/cloud-sdk-setup.sh
#        then: source /projects/sandbox/.runtime/android/env.sh
# Installs only packages covered by "android-sdk-license" and records only that licence.
set -euo pipefail

if [ "${ROVA_ACCEPT_ANDROID_SDK_LICENSE:-}" != "yes" ]; then
    echo "Refusing: the owner must approve the Android SDK License Agreement (ROVA_ACCEPT_ANDROID_SDK_LICENSE=yes)." >&2
    exit 1
fi

root="${ROVA_ANDROID_RUNTIME:-/projects/sandbox/.runtime/android}"
jdk="${ROVA_JDK21:-$HOME/.local/share/mise/installs/java/corretto-21}"
[ -x "$jdk/bin/javac" ] || { echo "JDK 21 not found at $jdk; set ROVA_JDK21." >&2; exit 1; }
mkdir -p "$root"/{sdk/cmdline-tools,gradle-home,home,tmp}
# The default home and /tmp may not be writable in a sandbox.
export JAVA_TOOL_OPTIONS="-Djava.io.tmpdir=$root/tmp -Duser.home=$root/home"

tools="$root/sdk/cmdline-tools/19.0"
if [ ! -x "$tools/bin/sdkmanager" ]; then
    curl -sSfo "$root/tmp/ct.zip" https://dl.google.com/android/repository/commandlinetools-linux-13114758_latest.zip
    echo "5fdcc763663eefb86a5b8879697aa6088b041e70  $root/tmp/ct.zip" | sha1sum -c --quiet -
    unzip -q "$root/tmp/ct.zip" -d "$root/tmp/ct"
    mv "$root/tmp/ct/cmdline-tools" "$tools"
    rm -rf "$root/tmp/ct" "$root/tmp/ct.zip"
fi

if [ ! -f "$root/sdk/platforms/android-37.2/package.xml" ] || [ ! -d "$root/sdk/build-tools/36.0.0" ]; then
    # One "y" only: it answers the android-sdk-license prompt. Any other licence prompt gets no
    # answer, so its package is not installed. platform-tools is left out (not needed to test or build).
    printf 'y\n' | JAVA_HOME="$jdk" "$tools/bin/sdkmanager" --sdk_root="$root/sdk" \
    "platforms;android-37.2" "build-tools;36.0.0"
fi
[ -f "$root/sdk/platforms/android-37.2/package.xml" ] && [ -d "$root/sdk/build-tools/36.0.0" ] ||
    { echo "SDK packages were not installed." >&2; exit 1; }
[ "$(ls "$root/sdk/licenses")" = android-sdk-license ] ||
    { echo "Unexpected licence record in $root/sdk/licenses; check it." >&2; exit 1; }

cat > "$root/env.sh" <<EOF
export JAVA_HOME="$jdk"
export ANDROID_HOME="$root/sdk"
export GRADLE_USER_HOME="$root/gradle-home"
export TMPDIR="$root/tmp"
export JAVA_TOOL_OPTIONS="-Djava.io.tmpdir=$root/tmp -Duser.home=$root/home"
export PATH="$jdk/bin:\$PATH"
EOF
echo "OK. Run: source $root/env.sh"
