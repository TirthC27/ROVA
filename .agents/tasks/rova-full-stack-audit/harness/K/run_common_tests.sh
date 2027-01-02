#!/usr/bin/env bash
# Agent K: run :core:common unit tests on a plain Kotlin/JVM (not the Gradle/AGP task). Sources come from the
# audited commit, exported to /tmp. Network use: Gradle distribution and Maven artifacts only.
set -uo pipefail
SNAPSHOT=21b66d148f5c474e3d59be78e90ea65ceed542bf
WT=/projects/sandbox/ROVA/.worktrees/full-stack-audit
T="$WT/.agents/tasks/rova-full-stack-audit"
R=/tmp/rova-audit/K
rm -rf "$R" && mkdir -p "$R/src" "$R/gradle-home" "$T/K/common_junit"
git -C "$WT" archive "$SNAPSHOT" android | tar -x -C "$R/src"
cp -r "$T/harness/K/common" "$R/harness"
cp -r "$R/src/android/gradle" "$R/harness/gradle"
cp "$R/src/android/gradlew" "$R/harness/gradlew"
rm -f "$R/harness/gradle/libs.versions.toml" "$R/harness/gradle/gradle-daemon-jvm.properties"
export JAVA_HOME=/root/.local/share/mise/installs/java/corretto-21
export GRADLE_USER_HOME="$R/gradle-home"
export PATH="$JAVA_HOME/bin:/usr/bin:/bin"
cd "$R/harness"
sh ./gradlew --no-daemon --console=plain -Prova.src="$R/src" test > "$T/K/common_tests.log" 2>&1
rc=$?
cp build/test-results/test/*.xml "$T/K/common_junit/" 2>/dev/null
echo "gradle exit=$rc" >> "$T/K/common_tests.log"
tail -25 "$T/K/common_tests.log"
