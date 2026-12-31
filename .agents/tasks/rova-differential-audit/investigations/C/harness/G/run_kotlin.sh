#!/usr/bin/env bash
# Investigation C: adapted COPY of the baseline Agent G Kotlin runner (the original is not modified).
# Builds and runs the plain Kotlin/JVM live-stack harness against the API server that run_live.py started on 127.0.0.1
# in the same tool call. The Android sources are ALWAYS main 63bcb0e (exported from .worktrees/diffaudit-c-main), so a
# run under label pr15 is Baseline B (Android main + backend #15). Network use: Gradle distribution and Maven only.
set -euo pipefail
R=/tmp/rova-c/g
SCRATCH=/projects/sandbox/ROVA/.worktrees/differential-audit/.agents/tasks/rova-differential-audit/scratch/C
OUT="$AUDIT_TMP/G/$AUDIT_LABEL/kotlin_out"
LOG="$AUDIT_TMP/G/$AUDIT_LABEL/kotlin_gradle.log"
rm -rf "$R/harness" "$R/android-src" && mkdir -p "$R/android-src" "$SCRATCH/cache/gradle-home" "$OUT"
git -C /projects/sandbox/ROVA/.worktrees/diffaudit-c-main archive HEAD android contracts | tar -x -C "$R/android-src"
cp -r "$AUDIT_TMP/harness/G/kotlin" "$R/harness"
cp -r "$R/android-src/android/gradle" "$R/harness/gradle"
cp "$R/android-src/android/gradlew" "$R/harness/gradlew"
rm -f "$R/harness/gradle/libs.versions.toml" "$R/harness/gradle/gradle-daemon-jvm.properties"
export JAVA_HOME=/root/.local/share/mise/installs/java/corretto-21
export GRADLE_USER_HOME="$SCRATCH/cache/gradle-home"
export PATH="$JAVA_HOME/bin:/usr/bin:/bin"
# audit_run.sh points proxy variables at a closed port for the backend; Gradle needs Maven Central for its own
# dependencies, so unset them for this process only. The code under test only talks to 127.0.0.1.
unset HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy
cd "$R/harness"
set +e
sh ./gradlew --no-daemon --console=plain -Prova.src="$R/android-src" -Prova.audit.out="$OUT" \
  -Prova.g.session="/tmp/rova-c/g/work/kotlin_session.json" -Dorg.gradle.jvmargs=-Xmx1g test > "$LOG" 2>&1
rc=$?
set -e
mkdir -p "$OUT/junit"
cp build/test-results/test/*.xml "$OUT/junit/" 2>/dev/null || true
echo "android source: main 63bcb0e; backend label=$AUDIT_LABEL ref=$AUDIT_REF_SHA; gradle exit=$rc" >> "$LOG"
tail -25 "$LOG"
exit $rc
