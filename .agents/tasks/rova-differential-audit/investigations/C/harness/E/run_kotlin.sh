#!/usr/bin/env bash
# Investigation C: adapted COPY of the baseline Agent E runner (harness/E/run_kotlin.sh; the original is not modified).
# Builds and runs the plain Kotlin/JVM contract harness against the Android sources of main 63bcb0e (exported from
# the detached worktree .worktrees/diffaudit-c-main with `git archive HEAD`; nothing is built in a worktree).
# No Android SDK, no AGP, no app module. Network use: Gradle distribution and Maven artifacts only; the code under
# test talks to MockWebServer or reads capture files.
#
#   bash run_kotlin.sh                 # captures: every investigations/C/E/<label>/backend_captures.json present
#   AUDIT_ANDROID_TREE=<tree-ish> AUDIT_OUT_LABEL=<label> bash run_kotlin.sh
#       compiles the Android sources of another tree instead (used for the trees `git merge-tree --write-tree`
#       computes for main + a PR, without merging); outputs go to E/kotlin_out_<label>.
set -euo pipefail
AUDIT_WT=/projects/sandbox/ROVA/.worktrees/differential-audit
SRC_WT=/projects/sandbox/ROVA/.worktrees/diffaudit-c-main
T="$AUDIT_WT/.agents/tasks/rova-differential-audit/investigations/C"
SCRATCH="$AUDIT_WT/.agents/tasks/rova-differential-audit/scratch/C"
R=/tmp/rova-c/E
TREE="${AUDIT_ANDROID_TREE:-HEAD}"
OUT="$T/E/kotlin_out${AUDIT_OUT_LABEL:+_$AUDIT_OUT_LABEL}"
LOG="$T/E/kotlin_gradle${AUDIT_OUT_LABEL:+_$AUDIT_OUT_LABEL}.log"
SHA=$(git -C "$SRC_WT" rev-parse "$TREE")
rm -rf "$R/src" "$R/harness" && mkdir -p "$R/src" "$SCRATCH/cache/gradle-home" "$OUT"
git -C "$SRC_WT" archive "$TREE" android contracts | tar -x -C "$R/src"
cp -r "$T/harness/E/kotlin" "$R/harness"
export JAVA_HOME=/root/.local/share/mise/installs/java/corretto-21
export GRADLE_USER_HOME="$SCRATCH/cache/gradle-home"
export PATH="$JAVA_HOME/bin:/usr/bin:/bin"
caps=""
for L in main pr11 pr13 pr14 pr15; do
  f="$T/E/$L/backend_captures.json"
  [[ -f "$f" ]] && caps="${caps:+$caps,}$L=$f"
done
wire=""
for L in main pr15; do
  f="$T/E/$L/wire_captures.json"
  [[ -f "$f" ]] && wire="${wire:+$wire,}$L=$f"
done
cd "$R/harness"
# Gradle wrapper of the audited android/ project (9.6.0), pointed at the harness project.
cp -r "$R/src/android/gradle" "$R/harness/gradle"
cp "$R/src/android/gradlew" "$R/harness/gradlew"
rm -f "$R/harness/gradle/libs.versions.toml" "$R/harness/gradle/gradle-daemon-jvm.properties"
set +e
sh ./gradlew --no-daemon --console=plain -Prova.src="$R/src" -Prova.audit.out="$OUT" \
  -Prova.audit.captures="$caps" -Prova.audit.wire="$wire" "$@" test > "$LOG" 2>&1
rc=$?
set -e
rm -rf "$OUT/junit" && mkdir -p "$OUT/junit"
cp -r build/test-results/test/*.xml "$OUT/junit/" 2>/dev/null || true
echo "android source (tree-ish $TREE) object=$SHA captures=$(echo "$caps" | tr ',' '\n' | cut -d= -f1 | tr '\n' ' ')" >> "$LOG"
echo "gradle exit=$rc" >> "$LOG"
tail -40 "$LOG"
