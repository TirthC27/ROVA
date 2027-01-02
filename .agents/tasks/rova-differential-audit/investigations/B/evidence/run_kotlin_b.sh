#!/usr/bin/env bash
# Investigation B: the baseline's plain Kotlin/JVM DTO harness (harness/E/kotlin, unmodified) compiled against the
# Android sources of main 63bcb0e and fed with backend captures produced by a given backend ref.
#   bash run_kotlin_b.sh <label> <captures.json>
# Sources are exported to /tmp (never built in a worktree). No Android SDK, no app module. Network: Gradle
# distribution and Maven artifacts only; the code under test talks to MockWebServer.
set -euo pipefail
ANDROID_REF=${ANDROID_REF:-63bcb0e525d6ff1c9c148ea19a058875fc01ead7}
REPO=/projects/sandbox/ROVA/.worktrees/differential-audit
S="$REPO/.agents/tasks/rova-differential-audit/scratch/B"
HSRC=/projects/sandbox/ROVA/.worktrees/full-stack-audit/.agents/tasks/rova-full-stack-audit/harness/E/kotlin
label="${1:?label}"; captures="${2:?captures}"
R=/tmp/rova-b-kotlin
OUT="$S/runs/kotlin_$label"
rm -rf "$R" && mkdir -p "$R/src" "$OUT"
git -C "$REPO" archive "$ANDROID_REF" android contracts | tar -x -C "$R/src"
cp -r "$HSRC" "$R/harness"
export JAVA_HOME=/root/.local/share/mise/installs/java/corretto-21
export GRADLE_USER_HOME="$S/gradle-home"
export PATH="$JAVA_HOME/bin:/usr/bin:/bin"
cd "$R/harness"
cp -r "$R/src/android/gradle" "$R/harness/gradle"
cp "$R/src/android/gradlew" "$R/harness/gradlew"
rm -f "$R/harness/gradle/libs.versions.toml" "$R/harness/gradle/gradle-daemon-jvm.properties"
set +e
env -i PATH="$PATH" JAVA_HOME="$JAVA_HOME" GRADLE_USER_HOME="$GRADLE_USER_HOME" HOME="$S/home" LANG=C.UTF-8 \
  sh ./gradlew --no-daemon --console=plain -Prova.src="$R/src" -Prova.audit.out="$OUT" \
  -Prova.audit.captures="$captures" test >"$OUT/kotlin_gradle.log" 2>&1
rc=$?
set -e
mkdir -p "$OUT/junit"
cp -r build/test-results/test/*.xml "$OUT/junit/" 2>/dev/null || true
echo "gradle exit=$rc" >>"$OUT/kotlin_gradle.log"
tail -15 "$OUT/kotlin_gradle.log"
