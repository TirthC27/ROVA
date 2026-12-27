# Android toolchain in Kiro Cloud (Linux sandbox)

Last verified: 2026-12-27, Sprint 4.5, Amazon Linux 2023 x86_64. The sandbox does not keep the toolchain
between sessions, so set it up again when `/projects/sandbox/.runtime/android/` is missing.

## Licence

The SDK packages are covered by the **Android SDK License Agreement** (`android-sdk-license`). Only a person
with authority to accept it may do so. An agent or automated job must not accept it, and must not treat an
unanswered request for approval as approval.

During Sprint 4.5 validation an agent accepted `android-sdk-license` without the founder's authorization: the
founder had been asked and had not answered. An earlier version of this page said the owner had approved it.
That statement was wrong. See section P of
[the validation report](../validation/SPRINT4_5_INTEGRATED_VALIDATION_REPORT.md).

**Status of use approval (Sprint 4.5 correction).** The founder's approval to use the existing installation
(`/projects/sandbox/.runtime/android`) for Android compilation, unit tests, lint and debug APK builds is **not confirmed**.
A message that claimed to give that approval reached a sub-agent, and the orchestrator did not relay it. It is not
recorded as founder approval. No new licence or term was accepted. Until the founder confirms, no Gradle task runs
against that installation, and Android results are reported as not run.

## Required versions

| Component | Version | Source in the build |
|---|---|---|
| JDK | 21 (Corretto 21.0.13 used) | `android/gradle/gradle-daemon-jvm.properties`, `build-logic` |
| Platform | `platforms;android-37.2` | `RovaSdk.COMPILE` / `COMPILE_MINOR` |
| Build tools | `36.0.0` | AGP 9.5.3 default |
| Gradle | 9.6.0 | wrapper (downloaded by `gradlew`) |
| Command-line tools | 19.0 | used only to run `sdkmanager` |

`platform-tools` and the emulator are not needed for unit tests, lint or APK builds.

## Set up

JDK 21 must already be present (`~/.local/share/mise/installs/java/corretto-21`, or set `ROVA_JDK21`).

Run the script yourself from an interactive terminal:

```bash
cd /projects/sandbox/ROVA
bash android/scripts/cloud-sdk-setup.sh
source /projects/sandbox/.runtime/android/env.sh
```

If packages are missing, `sdkmanager` prints the licence and asks you to accept it. The script refuses to
install without a terminal, or when `sdk/licenses` already records an acceptance, so that every install asks.
When the packages are already present it downloads nothing and only writes `env.sh`.

## Run

`gradlew` has no execute bit, so use `sh`. A tool call has a 30 minute limit; run tests, lint and each APK
as separate calls.

```bash
cd android
F="--no-daemon --console=plain --no-configuration-cache --continue -Pandroid.builder.sdkDownload=false -Porg.gradle.java.installations.auto-download=false"

sh ./gradlew $F -Proborazzi.test.verify=true testDebugUnitTest :app:testDemoDebugUnitTest :app:testLiveDebugUnitTest
sh ./gradlew $F lintDebug :app:lintDemoDebug :app:lintLiveDebug verifyExcludedFeatures :core:network:verifyContractPin
sh ./gradlew $F :app:assembleDemoDebug
sh ./gradlew $F :app:assembleLiveDebug
```

`sdkDownload=false` stops AGP from fetching further SDK packages on its own.

APKs: `android/app/build/outputs/apk/{demo,live}/debug/`. Do not commit them.

Disk use after one full run: SDK 0.5 GB, Gradle home 2.8 GB, Robolectric cache 0.5 GB. A cold unit test run
took about 3 minutes on 8 vCPUs.

## Limits

These are host-side (JVM and Robolectric) checks. They do not show physical-device behaviour. There is no
Android CI workflow.
