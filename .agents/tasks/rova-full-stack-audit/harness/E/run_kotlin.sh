#!/usr/bin/env bash
# Agent E: build and run the plain Kotlin/JVM contract harness against the audited Android sources.
# No Android SDK, no AGP, no app module. Sources are exported from the audited commit into /tmp (never built in the
# worktree). Network use: Gradle distribution and Maven artifacts only; the code under test talks to MockWebServer.
set -euo pipefail
SNAPSHOT=21b66d148f5c474e3d59be78e90ea65ceed542bf
WT=/projects/sandbox/ROVA/.worktrees/full-stack-audit
T="$WT/.agents/tasks/rova-full-stack-audit"
R=/tmp/rova-audit/E
OUT="$T/E/kotlin_out"
rm -rf "$R/src" "$R/harness" && mkdir -p "$R/src" "$R/gradle-home" "$OUT"
git -C "$WT" archive "$SNAPSHOT" android contracts | tar -x -C "$R/src"
cp -r "$T/harness/E/kotlin" "$R/harness"
export JAVA_HOME=/root/.local/share/mise/installs/java/corretto-21
export GRADLE_USER_HOME="$R/gradle-home"
export PATH="$JAVA_HOME/bin:/usr/bin:/bin"
cd "$R/harness"
# Gradle wrapper of the audited android/ project (9.6.0), pointed at the harness project.
cp -r "$R/src/android/gradle" "$R/harness/gradle"
cp "$R/src/android/gradlew" "$R/harness/gradlew"
rm -f "$R/harness/gradle/libs.versions.toml" "$R/harness/gradle/gradle-daemon-jvm.properties"
set +e
sh ./gradlew --no-daemon --console=plain -Prova.src="$R/src" -Prova.audit.out="$OUT" \
  -Prova.audit.captures="$T/E/backend_captures.json" "$@" test > "$T/E/kotlin_gradle.log" 2>&1
rc=$?
set -e
mkdir -p "$OUT/junit"
cp -r build/test-results/test/*.xml "$OUT/junit/" 2>/dev/null || true
echo "gradle exit=$rc" >> "$T/E/kotlin_gradle.log"
tail -40 "$T/E/kotlin_gradle.log"
