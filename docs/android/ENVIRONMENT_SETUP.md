# Android environment setup

Owner: Kiro Local. Last verified: 2026-12-17 on the development laptop (Windows 11, i5-13500HX, 20 logical cores, 15.7 GB RAM).

## Verified toolchain

| Item | Found | Used by the build |
|---|---|---|
| JDK | `C:\Program Files\Java\jdk-21` (21.0.8), `jdk-25` on PATH, Gradle-provisioned Temurin 17 | JDK 21 runs the Gradle daemon (`gradle/gradle-daemon-jvm.properties`, `toolchainVersion=21`). `JAVA_HOME` already points to jdk-21. |
| Android Studio | 2026.2 (build 262.10968), bundled JBR (Studio itself needs Java 25) | Optional; any IDE works. |
| Android SDK | `C:\Users\chuda\AppData\Local\Android\Sdk`: platforms 34, 35, 36, 37.2; build-tools 33.0.1 to 37.0.0; emulator; NDK | `local.properties` → `sdk.dir`. `ANDROID_HOME` is **not set** (not required by Gradle). |
| ADB | platform-tools 37.0.3 | No devices were connected at verification time. |
| Emulator | AVD `Medium_Phone_API_36.0` (android-36, `google_apis_playstore`), WHPX acceleration usable | Play Store image supports Google sign-in and Play Billing test tracks. |
| Gradle | Wrapper 9.6.0 (`gradlew.bat`) | Minimum and default Gradle for AGP 9.5.3. |
| Network | Google Maven, Maven Central and Gradle Plugin Portal reachable | Required for the first build. |

## Pinned versions and why

| Component | Version | Reason |
|---|---|---|
| AGP | 9.5.3 | Latest stable (9.6 is RC). Requires Gradle ≥ 9.6.0, build-tools ≥ 36.0.0, JDK ≥ 17. AGP 9 built-in Kotlin is used; there is no `kotlin-android` plugin. |
| Kotlin (KGP, Compose compiler, serialization plugin) | 2.4.21 | Kotlin 2.5.0 was tried first. Hilt 2.61 can read Kotlin metadata only up to 2.4, so `:app:hiltJavaCompileDebug` failed. See ADR-A004. |
| KSP | 2.3.16 | KSP2. Its version is not tied to the Kotlin version. |
| compileSdk | **37.2** | android-36 was the approved value, subject to verification. Verification failed: Compose BOM 2026.12.00 (ui 1.13.1), lifecycle 2.11.1 and OkHttp 5.5.1 require compileSdk ≥ 37 or 37.1, and `checkDebugAarMetadata` failed in 74 places. See ADR-A003. |
| targetSdk | 36 | Approved value, unchanged. |
| minSdk | 26 | Approved value. |
| Java bytecode target | 17 | Android modules. Build logic targets 21. |

The full catalog is in `android/gradle/libs.versions.toml`.

## Build outputs outside OneDrive

The repository lives under OneDrive. OneDrive syncing tens of thousands of build intermediates causes file locks and uploads. When the project path contains `OneDrive`, the root convention plugin redirects every module's build directory to `%LOCALAPPDATA%\rova-android-build\<module path>`. You can override this with `-Prova.buildRoot=<dir>`. APKs are therefore at `%LOCALAPPDATA%\rova-android-build\app\outputs\apk\debug\app-debug.apk`. See ADR-A005.

## First-time setup

1. Install JDK 21 and the Android SDK with platform `android-37.2` and build-tools 36+. Both are already present on this machine.
2. Create `android/local.properties` with `sdk.dir=C:\\Users\\<you>\\AppData\\Local\\Android\\Sdk`. The file is gitignored.
3. Copy `android/config.template.properties` to `android/config.local.properties` (gitignored) and fill in the values you have. Empty values produce honest "not configured" states.
4. Build the demo APK (default environment) with `cd android` and `./scripts/gw.ps1 :app:assembleDemoDebug`. See `DEMO_MODE.md` for demo and live usage.

## Running Gradle on this machine

`scripts/gw.ps1` runs `gradlew.bat` through `cmd.exe` and redirects output to `%TEMP%\rova-gradle-*.log`. Gradle's launcher can swallow console output in agent shells. Do not start Gradle with `Start-Process` from agent shells, because the calling shell returns before the build finishes.

Examples:

```powershell
./scripts/gw.ps1 assembleDebug
./scripts/gw.ps1 :core:navigation:testDebugUnitTest
./scripts/gw.ps1 verifyExcludedFeatures
```

## Resource constraints observed

- About 1.4 GB of RAM was free at verification time. A browser was using about 3.5 GB.
- Gradle uses `-Xmx3072m`; the Kotlin daemon uses `-Xmx1536m` (`gradle.properties`). With 2.5 GB, dex merging two app variants in one build ran out of memory (D8 OOM). Build one app variant per invocation, for example `:app:assembleDemoDebug`.
- A cold `assembleDebug` of all 36 modules took about 7 minutes.
- Running several Gradle builds at once, or Gradle plus the emulator, is slow on this machine. Close large applications before running emulator tests.

## Linux agent sandbox (2026-12-25)

Used for B-31. The home directory and `/tmp` are read-only or not usable, so everything lives under `/projects/sandbox/.runtime/android/` (about 5 GB: Temurin 21.0.13.1 at `jdk21/`, SDK at `sdk/` with cmdline-tools 13114758, `platforms;android-37.2` and `build-tools;36.0.0`/`37.0.0`, Gradle user home at `gradle-home/`). Source `env.sh` there before building. It sets `JAVA_HOME`, `ANDROID_HOME`, `GRADLE_USER_HOME`, `TMPDIR`, and `JAVA_TOOL_OPTIONS=-Djava.io.tmpdir=… -Duser.home=…`. Robolectric downloads `android-all` to `~/.m2`, so `user.home` must be writable. `android/local.properties` holds `sdk.dir` (gitignored). The checked-out `gradlew` has no exec bit, so run it as `sh ./gradlew` and leave the file mode unchanged. Background processes do not outlive a shell call, so builds run in the foreground.

Roborazzi goldens are platform-independent here: the Windows-recorded goldens of 69f6e03 verify pixel-identical (32/32 design system, 4/4 brand) on Linux when built from 69f6e03 itself. Robolectric native graphics renders with the fonts inside the `android-all` jar, not host fonts. A golden failure on Linux therefore means a code or golden change, not the host (TEST_REPORT, 2026-12-25 "Pre-existing failures").

## Open environment items

- `ANDROID_HOME` / `ANDROID_SDK_ROOT` are not set. This is optional because `local.properties` is used.
- No physical device has been verified.
- Release signing is not configured. Release signing needs an owner-held keystore and is out of scope until the owner approves a release.
