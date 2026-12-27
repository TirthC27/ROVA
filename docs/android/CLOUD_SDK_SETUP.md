# Android toolchain in Kiro Cloud (Linux sandbox)

Last verified: 2026-12-27, Sprint 4.5, Amazon Linux 2023 x86_64. The sandbox does not keep the toolchain
between sessions, so set it up again when `/projects/sandbox/.runtime/android/` is missing.

## Licence

The owner approved the **Android SDK License Agreement** (`android-sdk-license`) for Sprint 4.5 validation
only. A later sprint needs its own approval. No other Android licence (preview or otherwise) is approved.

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

```bash
cd /projects/sandbox/ROVA
ROVA_ACCEPT_ANDROID_SDK_LICENSE=yes bash android/scripts/cloud-sdk-setup.sh
source /projects/sandbox/.runtime/android/env.sh
```

Set the variable only when the owner has approved the licence for the current work.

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
