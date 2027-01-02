# Investigation A — testing record

Format: TASK_SPEC.md section 21 (test ID, purpose, exact command, environment, dependencies, test data source, expected, actual, status, evidence). Statuses: PASS / FAIL / BLOCKED / NOT EXECUTED / NOT APPLICABLE. Blocked is never passing.

Common environment: Kiro sandbox, Linux x86_64. Audit worktree `/projects/sandbox/ROVA/.worktrees/differential-audit` (branch `audit/differential-63bcb0e`, HEAD 810564e = 63bcb0e plus setup docs). Android sources are those of 63bcb0e525d6ff1c9c148ea19a058875fc01ead7. No environment variable values, process command lines or secrets were printed. No paid provider, no backend server and no database were used.

## TEST-A-01 Android SDK and tool availability
- Purpose: decide whether the owner-reported Android build and unit tests can be reproduced.
- Command: `for v in ANDROID_HOME ANDROID_SDK_ROOT; do [ -n "${!v+x}" ] && echo "$v set" || echo "$v unset"; done; command -v sdkmanager adb aapt2 avdmanager emulator kotlinc java gradle psql postgres pg_ctl initdb docker podman`; `ls android/local.properties`; `timeout 60 find / -xdev \( -name android.jar -o -name sdkmanager -o -name build-tools -o -name platform-tools \)`; `docker info`; `podman info`.
- Environment: as above. Dependencies: none. Test data: none.
- Expected: an Android SDK is present, or its absence is confirmed.
- Actual: ANDROID_HOME and ANDROID_SDK_ROOT unset; sdkmanager, adb, aapt2, avdmanager, emulator, kotlinc absent; no android/local.properties; filesystem search found no android.jar, sdkmanager, build-tools or platform-tools; `docker info` and `podman info` exit 125. java and a mise gradle shim present; JDKs 11, 17, 21 (corretto-21.0.13), 22-25 installed under mise.
- Status: PASS (check completed); consequence for TEST-A-02/03: BLOCKED.
- Evidence: command output in this session.

## TEST-A-02 Android debug build at 63bcb0e
- Purpose: reproduce the owner-reported "Android build: PASS".
- Command (disposable detached worktree `/projects/sandbox/ROVA/.worktrees/diffaudit-a-63bcb0e` at 63bcb0e, removed afterwards with `git worktree remove --force`):
  1. `env -u ANDROID_HOME -u ANDROID_SDK_ROOT GRADLE_USER_HOME=/tmp/ga timeout 800 ./gradlew --no-daemon :app:assembleDemoDebug :app:assembleLiveDebug`
  2. same with `sh ./gradlew`
  3. `env -u ANDROID_HOME -u ANDROID_SDK_ROOT JAVA_HOME=<mise corretto-21> ANDROID_USER_HOME=/tmp/au GRADLE_USER_HOME=/tmp/ga timeout 1200 sh ./gradlew :app:assembleDemoDebug :app:assembleLiveDebug --no-daemon --console=plain`
- Environment: as above; SDK settings untouched (no local.properties created, no sdk.dir).
- Dependencies: Android SDK (absent). Test data: none.
- Expected: BUILD SUCCESSFUL if an SDK existed.
- Actual: (1) rc 126 "Permission denied" (gradlew has mode 644 in git). (2) rc 1 after 7 s: "Unable to download toolchain matching the requirements ({languageVersion=21 …})" because gradle/gradle-daemon-jvm.properties requests toolchain 21 and the default JDK is 25. (3) rc 1, "BUILD FAILED in 1m 12s": "Could not determine the dependencies of task ':app:compileDemoDebugJavaWithJavac'. > SDK location not found." build-logic compiled (4 tasks executed).
- Status: BLOCKED (no Android SDK).
- Evidence: logs kept in scratch during the run (deleted with scratch); key lines quoted here.

## TEST-A-03 Android unit tests (all modules) at 63bcb0e
- Purpose: reproduce the owner-reported "1,001 tests, 0 failures, 8 skipped".
- Command: `env -u ANDROID_HOME -u ANDROID_SDK_ROOT JAVA_HOME=<mise corretto-21> ANDROID_USER_HOME=/tmp/au GRADLE_USER_HOME=/tmp/ga timeout 600 sh ./gradlew testDebugUnitTest --no-daemon --console=plain` (same disposable worktree).
- Expected: test results for all modules.
- Actual: rc 1, "BUILD FAILED in 11s": "Could not determine the dependencies of task ':core:brand:testDebugUnitTest'. > SDK location not found."
- Status: BLOCKED (no Android SDK). The owner-reported result remains external evidence. Static count for context: 963 `@Test` annotations in `*/src/test/` files at 63bcb0e (`grep -rl '@Test' --include=*.kt android | grep /src/test/ | xargs grep -h '@Test' | wc -l`); 988 including androidTest. Addendum 1 says the 1,001 figure excluded :app unit tests; not verifiable here.

## TEST-A-04 Existing unit tests of :core:model, :core:common and :core:network on plain JVM
- Purpose: reproduce the part of the Android unit suite that does not need the Android SDK (includes CrowdDisplayTest for FINDING-514 and ContractConformanceTest against the 0.11.0 pin).
- Command: `git -C <audit worktree> archive 63bcb0e525d6ff1c9c148ea19a058875fc01ead7 android contracts | tar -x -C /tmp/diffa/src`; harness project `scratch/A/jvm-harness` (Kotlin JVM 2.4.21 + serialization plugin; dependencies kotlinx-serialization-json 1.13.0, retrofit 3.0.0, converter-kotlinx-serialization 3.0.0, okhttp 5.5.1, coroutines 1.11.0, dagger/hilt-core 2.61, junit 4.13.2, mockwebserver3 5.5.1, coroutines-test 1.11.0, snakeyaml 2.7 — the versions in android/gradle/libs.versions.toml at 63bcb0e; main sources of the three modules minus NetworkModule.kt and ConnectivityMonitor.kt, test sources of the three modules unchanged); run with the project's Gradle 9.6.0 wrapper: `JAVA_HOME=<mise corretto-21> GRADLE_USER_HOME=/tmp/diffa/gh sh ./gradlew --no-daemon --console=plain -Prova.src=/tmp/diffa/src test`.
- Environment: JDK corretto-21, no Android SDK, no AGP; sources built only in /tmp.
- Dependencies: Maven Central (artifacts only). Test data: the repository's own test fixtures and contracts/openapi.yaml at 63bcb0e.
- Expected: all 79 `@Test` methods of these modules run (6 + 14 + 59).
- Actual: rc 0, "BUILD SUCCESSFUL in 57s"; 13 test classes, 79 tests, 0 failures, 0 errors, 0 skipped. Classes: CommonTest 5, OpenDataAttributionTest 9, CrowdDisplayTest 6, AuthRefreshTest 6, BaseUrlAndPaginationTest 6, ErrorMappingTest 8, VenuesAndAttributionsTest 8, ContractConformanceTest 4, ResponseDecodingTest 5, HeadersAndEnvironmentTest 8, RedactingLoggerAndEnumTest 3, CrowdDisplayStateTest 3, MapperSemanticsTest 8.
- Status: PASS (for these 79 tests only; built with a plain Kotlin JVM harness, not with AGP, so this does not reproduce the Android build or the other 35 modules).
- Evidence: JUnit XML parsed in this session (copied to scratch, deleted with scratch).

## TEST-A-05 Hosted legal pages linked from the app
- Purpose: check that the URLs in LegalLinks.kt (FINDING-502) serve documents, since the page sources are not in the repository.
- Command: `web_fetch` of https://its-rova.app/terms, /privacy, /refunds, /community-guidelines, /contact, /delete-account (public, read-only).
- Expected: each URL returns a legal document.
- Actual: all six returned document text. Version histories: Terms 2.1, Refunds 1.1, Community Guidelines 1.1, Contact 2.1, Delete account 1.1, all effective 31 December 2026; Privacy returned its document and version history. Terms 2.1 §2.1/§2.4 (acceptance + 18+) and §13.6 (photo deleted with the post) were used for NEW-A-003 and NEW-A-004.
- Status: PASS (availability on 2027-01-01 only; content not compared with any repository source because none is on main).

## TEST-A-06 Static source checks (git, grep)
- Purpose: revalidate the 51 in-scope findings and inventory the Android change set.
- Commands (all read-only, in the audit worktree): `git log --oneline 21b66d1..63bcb0e`; `git diff --numstat -M 21b66d1 63bcb0e`; per finding `git cat-file -e 63bcb0e:<path>` and `git diff --quiet 21b66d1 63bcb0e -- <path>` for every cited path; targeted `git diff 21b66d1 63bcb0e -- <file>`, `grep -rn`, `sed -n` on current files; `git show <ref>:<path>` on 0159176, 68cbe70, b9abaf9, cab2a85, 9302111; `git merge-base --is-ancestor cab2a85 <ref>` for 0159176, 2d9e6a3, a3d7320, 68cbe70, b9abaf9, 63bcb0e; `git diff --name-status 63bcb0e b9abaf9 -- android docs`.
- Expected/Actual: results are cited per finding in finding_evidence.json and REPORT.md.
- Status: PASS (static; STATICALLY VERIFIED evidence only).

## TEST-A-07 Disposable PostgreSQL (port 55441)
- Purpose: none in this scope; no Android finding needed a database.
- Status: NOT APPLICABLE. Not started. Note for other investigations: the baseline's audit_run.sh provisions PostgreSQL 16 + PostGIS 3.4 through micromamba into /tmp per call; it was not exercised here.

## TEST-A-08 Device, emulator and instrumentation tests
- Purpose: runtime behaviour of the new screens (creator application, postcards, crop, wave navigation), frame timing on the Nothing Phone (3a).
- Status: BLOCKED (no SDK, emulator or device). The androidTest sources added on main (CreatorJourneyTest, CreatorMotionTest, CreatorPaintTest, FootprintCropTest, PhaseTwoInteractionTest, PostcardCaptureTest, RefinementCaptureTest) were not run.

## Secret scan of deliverables
- Command: `grep -rEc '(AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY|ghp_[A-Za-z0-9]{36}|AIza[0-9A-Za-z_-]{35}|xox[baprs]-|sk_live_|password\s*[:=]\s*\S+|secret\s*[:=]\s*\S+)'` over investigations/A — result recorded in REPORT.md (counts only).
