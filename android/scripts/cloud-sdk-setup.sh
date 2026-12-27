#!/usr/bin/env bash
# Android toolchain for Linux cloud sandboxes. See docs/android/CLOUD_SDK_SETUP.md.
# Usage: bash android/scripts/cloud-sdk-setup.sh      (from an interactive terminal)
#        then: source /projects/sandbox/.runtime/android/env.sh
# This script never accepts a licence. When packages must be installed, sdkmanager shows the licence
# and the person at the terminal answers. There is no flag or environment variable that answers for them.
set -euo pipefail

root="${ROVA_ANDROID_RUNTIME:-/projects/sandbox/.runtime/android}"
jdk="${ROVA_JDK21:-$HOME/.local/share/mise/installs/java/corretto-21}"
[ -x "$jdk/bin/javac" ] || { echo "JDK 21 not found at $jdk; set ROVA_JDK21." >&2; exit 1; }
mkdir -p "$root"/{sdk/cmdline-tools,gradle-home,home,tmp}
# The default home and /tmp may not be writable in a sandbox.
export JAVA_TOOL_OPTIONS="-Djava.io.tmpdir=$root/tmp -Duser.home=$root/home"

missing=false
[ -f "$root/sdk/platforms/android-37.2/package.xml" ] && [ -d "$root/sdk/build-tools/36.0.0" ] || missing=true
if $missing; then
    # Checked before any download.
    [ -t 0 ] && [ -t 1 ] ||
        { echo "Refusing: installing the SDK needs a person at an interactive terminal to read and answer the licence." >&2; exit 1; }
    # With a licence already on record sdkmanager would install without asking.
    [ ! -e "$root/sdk/licenses" ] ||
        { echo "Refusing: $root/sdk/licenses already records an acceptance. Review and remove it, then run again." >&2; exit 1; }
fi

tools="$root/sdk/cmdline-tools/19.0"
if [ ! -x "$tools/bin/sdkmanager" ]; then
    curl -sSfo "$root/tmp/ct.zip" https://dl.google.com/android/repository/commandlinetools-linux-13114758_latest.zip
    echo "5fdcc763663eefb86a5b8879697aa6088b041e70  $root/tmp/ct.zip" | sha1sum -c --quiet -
    unzip -q "$root/tmp/ct.zip" -d "$root/tmp/ct"
    mv "$root/tmp/ct/cmdline-tools" "$tools"
    rm -rf "$root/tmp/ct" "$root/tmp/ct.zip"
fi

if $missing; then
    # platform-tools is left out (not needed to test or build). Decline any licence you do not want to accept.
    JAVA_HOME="$jdk" "$tools/bin/sdkmanager" --sdk_root="$root/sdk" \
        "platforms;android-37.2" "build-tools;36.0.0"
fi
[ -f "$root/sdk/platforms/android-37.2/package.xml" ] && [ -d "$root/sdk/build-tools/36.0.0" ] ||
    { echo "SDK packages were not installed." >&2; exit 1; }

cat > "$root/env.sh" <<EOF
export JAVA_HOME="$jdk"
export ANDROID_HOME="$root/sdk"
export GRADLE_USER_HOME="$root/gradle-home"
export TMPDIR="$root/tmp"
export JAVA_TOOL_OPTIONS="-Djava.io.tmpdir=$root/tmp -Duser.home=$root/home"
export PATH="$jdk/bin:\$PATH"
EOF
echo "OK. Run: source $root/env.sh"
