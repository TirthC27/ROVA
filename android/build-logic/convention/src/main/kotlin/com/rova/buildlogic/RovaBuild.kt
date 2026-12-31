package com.rova.buildlogic

import com.android.build.api.dsl.ApplicationExtension
import com.android.build.api.dsl.LibraryExtension
import org.gradle.api.GradleException
import org.gradle.api.JavaVersion
import org.gradle.api.Project
import org.gradle.api.artifacts.MinimalExternalModuleDependency
import org.gradle.api.artifacts.ProjectDependency
import org.gradle.api.artifacts.VersionCatalog
import org.gradle.api.artifacts.VersionCatalogsExtension
import org.gradle.api.provider.Provider
import org.gradle.api.tasks.testing.Test
import org.gradle.kotlin.dsl.getByType

/**
 * Android SDK levels (see docs/android/ENVIRONMENT_SETUP.md and ADR-A003).
 * targetSdk 36 and minSdk 33 (Android 13) are the approved values. minSdk was raised from 26 to
 * 33 by user decision on 2026-12-30 (docs/android/performance/MINSDK33_ADR_AMENDMENT.md); the
 * supported range is Android 13 and newer. compileSdk is 37.2 because current
 * AndroidX/Compose/OkHttp releases refuse to build against android-36 (checkAarMetadata);
 * compileSdk only changes which APIs are visible at compile time, not runtime behaviour.
 */
object RovaSdk {
    const val COMPILE = 37
    const val COMPILE_MINOR = 2
    const val TARGET = 36
    const val MIN = 33
    val JAVA = JavaVersion.VERSION_17
}

val Project.libs: VersionCatalog
    get() = extensions.getByType<VersionCatalogsExtension>().named("libs")

fun VersionCatalog.lib(alias: String): Provider<MinimalExternalModuleDependency> =
    findLibrary(alias).orElseThrow { GradleException("Missing version catalog entry '$alias'") }

internal fun Project.configureAndroidApplication(extension: ApplicationExtension) {
    extension.apply {
        compileSdk = RovaSdk.COMPILE
        compileSdkMinor = RovaSdk.COMPILE_MINOR
        defaultConfig {
            minSdk = RovaSdk.MIN
            targetSdk = RovaSdk.TARGET
            testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
            vectorDrawables.useSupportLibrary = true
        }
        compileOptions {
            sourceCompatibility = RovaSdk.JAVA
            targetCompatibility = RovaSdk.JAVA
        }
        testOptions {
            unitTests.isIncludeAndroidResources = true
            unitTests.isReturnDefaultValues = false
        }
        lint {
            abortOnError = true
            checkReleaseBuilds = true
            warningsAsErrors = false
        }
        packaging {
            resources.excludes += setOf("/META-INF/{AL2.0,LGPL2.1}", "/META-INF/LICENSE*", "/META-INF/NOTICE*")
        }
    }
}

internal fun Project.configureAndroidLibrary(extension: LibraryExtension) {
    extension.apply {
        compileSdk = RovaSdk.COMPILE
        compileSdkMinor = RovaSdk.COMPILE_MINOR
        defaultConfig {
            minSdk = RovaSdk.MIN
            testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
            if (file("consumer-rules.pro").exists()) {
                consumerProguardFiles("consumer-rules.pro")
            }
        }
        compileOptions {
            sourceCompatibility = RovaSdk.JAVA
            targetCompatibility = RovaSdk.JAVA
        }
        testOptions {
            unitTests.isIncludeAndroidResources = true
            unitTests.isReturnDefaultValues = false
        }
        lint {
            abortOnError = true
            warningsAsErrors = false
        }
    }
}

/**
 * Host (unit) test rules:
 *  1. Host tests run against the debug variant only. Release/staging/perf host tests would
 *     duplicate work and cannot use debug-only test manifests.
 *  2. A module without a `src/test` directory has no host tests, so its Test tasks do not fail
 *     on "no tests discovered" (Gradle 9 default). Modules with test sources keep that check.
 */
internal fun Project.disableNonDebugHostTests() {
    tasks.matching {
        it.name == "testReleaseUnitTest" || it.name == "testStagingUnitTest" ||
            it.name.startsWith("test") && it.name.endsWith("PerfUnitTest")
    }
        .configureEach { enabled = false }
    if (!file("src/test").exists()) {
        tasks.withType(Test::class.java).configureEach { failOnNoDiscoveredTests.set(false) }
    }
}

/**
 * Gradle 9 fails a test task that runs no tests (`failOnNoDiscoveredTests`, default true). AGP still
 * creates `test<Variant>UnitTest` for every module, and Hilt/R classes on the test classpath make
 * Gradle think there are test sources, so modules without any host tests (`:core:demo`,
 * `:core:testing`, `:feature:terrain`) fail an aggregate `testDebugUnitTest`.
 *
 * Only for a module with no `.kt`/`.java` file under any `src/test*` source set is the check turned
 * off. A module with host-test sources keeps the default, so a misconfiguration that discovers no
 * tests (wrong runner, broken filter) still fails there.
 */
internal fun Project.allowNoTestsWithoutHostTestSources() {
    val testSourceSets = file("src").listFiles { dir -> dir.isDirectory && dir.name.startsWith("test") }.orEmpty()
    val hasHostTestSources = testSourceSets.any { dir ->
        dir.walkTopDown().any { it.isFile && (it.extension == "kt" || it.extension == "java") }
    }
    if (hasHostTestSources) return
    tasks.withType(Test::class.java).configureEach { failOnNoDiscoveredTests.set(false) }
}

/**
 * Architecture rules enforced at configuration time (Task 2):
 *  1. A :feature:* module never depends on another :feature:* module.
 *  2. :core:testing (fixtures, fakes, contract stubs) is reachable only from debug and test
 *     configurations, so release and staging builds cannot select mock sources.
 *  3. :core:demo (demo backend, seed data, simulated billing/auth/location) is reachable only
 *     from demo-flavour and test configurations (ADR-A013). The app disables every demo
 *     variant except demoDebug and demoPerf (a local, debug-signed performance build), so no
 *     demo variant is a distributable release and no release build can contain it.
 */
internal fun Project.enforceModuleGraphRules() {
    afterEvaluate {
        val isFeature = path.startsWith(":feature:")
        configurations.forEach { configuration ->
            val name = configuration.name
            val debugOrTestOnly = name.startsWith("debug") ||
                name.startsWith("test") ||
                name.startsWith("androidTest") ||
                name.startsWith("kspTest") ||
                name.startsWith("kspAndroidTest") ||
                name.startsWith("kspDebug")
            configuration.dependencies.withType(ProjectDependency::class.java).forEach { dependency ->
                val target = dependency.path
                if (isFeature && target.startsWith(":feature:") && target != path) {
                    throw GradleException(
                        "Module graph rule violated: $path depends on $target via '$name'. " +
                            "Feature modules must not depend on other feature modules; " +
                            "navigate through :core:navigation route contracts instead.",
                    )
                }
                val demoOrTestOnly = name.startsWith("demo") ||
                    name.startsWith("kspDemo") ||
                    name.startsWith("test") ||
                    name.startsWith("androidTest") ||
                    name.startsWith("kspTest") ||
                    name.startsWith("kspAndroidTest")
                if (target == ":core:demo" && path != ":core:demo" && !(path == ":app" && demoOrTestOnly)) {
                    throw GradleException(
                        "Module graph rule violated: $path depends on :core:demo via '$name'. " +
                            ":core:demo may only be added by :app in demo-flavour configurations.",
                    )
                }
                if (target == ":core:testing" && path != ":core:testing" && !debugOrTestOnly) {
                    throw GradleException(
                        "Module graph rule violated: $path depends on :core:testing via '$name'. " +
                            ":core:testing is allowed only in debug/test configurations.",
                    )
                }
            }
        }
    }
}
