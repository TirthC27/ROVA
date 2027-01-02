#!/usr/bin/env bash
# Agent G: build and run the plain Kotlin/JVM live-stack harness against the API server that run_live.py / run_demo.py
# started on 127.0.0.1 in the same tool call. Android sources come from the snapshot export made by audit_run.sh
# ($AUDIT_SRC); nothing is built in the worktree. Network use: Gradle distribution and Maven artifacts only.
set -euo pipefail
R=/tmp/rova-audit/g
OUT="$AUDIT_TMP/G/kotlin_out"
LABEL="${AUDIT_G_LABEL:-live}"
rm -rf "$R/harness" && mkdir -p "$R/gradle-home" "$OUT"
cp -r "$AUDIT_TMP/harness/G/kotlin" "$R/harness"
cp -r "$AUDIT_SRC/android/gradle" "$R/harness/gradle"
cp "$AUDIT_SRC/android/gradlew" "$R/harness/gradlew"
rm -f "$R/harness/gradle/libs.versions.toml" "$R/harness/gradle/gradle-daemon-jvm.properties"
export JAVA_HOME=/root/.local/share/mise/installs/java/corretto-21
export GRADLE_USER_HOME="$R/gradle-home"
export PATH="$JAVA_HOME/bin:/usr/bin:/bin"
# audit_run.sh points proxy variables at a closed port for the backend; Gradle needs Maven Central for its own
# dependencies, so unset them for this process only. The code under test only talks to 127.0.0.1.
unset HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy
cd "$R/harness"
set +e
sh ./gradlew --no-daemon --console=plain -Prova.src="$AUDIT_SRC" -Prova.audit.out="$OUT" \
  -Prova.g.session="/tmp/rova-audit/g/work/kotlin_session.json" -Dorg.gradle.jvmargs=-Xmx1g test \
  > "$AUDIT_TMP/G/kotlin_gradle_${LABEL}.log" 2>&1
rc=$?
set -e
mkdir -p "$OUT/junit_${LABEL}"
cp build/test-results/test/*.xml "$OUT/junit_${LABEL}/" 2>/dev/null || true
echo "gradle exit=$rc" >> "$AUDIT_TMP/G/kotlin_gradle_${LABEL}.log"
tail -25 "$AUDIT_TMP/G/kotlin_gradle_${LABEL}.log"
exit $rc
