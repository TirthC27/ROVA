// Agent E audit harness. Versions are the ones pinned in android/gradle/libs.versions.toml at the audited commit.
plugins {
    kotlin("jvm") version "2.4.21"
    kotlin("plugin.serialization") version "2.4.21"
}

val src: String = providers.gradleProperty("rova.src").get()
val auditOut: String = providers.gradleProperty("rova.audit.out").get()
val captures: String = providers.gradleProperty("rova.audit.captures").getOrElse("")
val wire: String = providers.gradleProperty("rova.audit.wire").getOrElse("")  // Investigation C
val androidRoot = "$src/android"

sourceSets {
    main {
        kotlin {
            srcDir("$androidRoot/core/model/src/main/kotlin")
            srcDir("$androidRoot/core/common/src/main/kotlin")
            srcDir("$androidRoot/core/network/src/main/kotlin")
            // Files that need the Android SDK (android.*, Hilt Android) or only wire Hilt modules.
            exclude("**/di/NetworkModule.kt", "**/network/ConnectivityMonitor.kt")
        }
    }
    test {
        kotlin {
            srcDir("$androidRoot/core/network/src/test/kotlin")
            srcDir("src/test/kotlin")
        }
    }
}

dependencies {
    implementation("org.jetbrains.kotlinx:kotlinx-serialization-json:1.13.0")
    implementation("com.squareup.retrofit2:retrofit:3.0.0")
    implementation("com.squareup.retrofit2:converter-kotlinx-serialization:3.0.0")
    implementation("com.squareup.okhttp3:okhttp:5.5.1")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-core:1.11.0")
    // Annotation-only use in the compiled sources (no annotation processing runs).
    implementation("javax.inject:javax.inject:1")
    implementation("com.google.dagger:dagger:2.61")
    implementation("com.google.dagger:hilt-core:2.61")

    testImplementation("junit:junit:4.13.2")
    testImplementation("com.squareup.okhttp3:mockwebserver3:5.5.1")
    testImplementation("org.jetbrains.kotlinx:kotlinx-coroutines-test:1.11.0")
    testImplementation("org.yaml:snakeyaml:2.7")
    testImplementation(kotlin("reflect"))
}

tasks.test {
    ignoreFailures = true
    systemProperty("rova.repoRoot", src)
    systemProperty("rova.audit.out", auditOut)
    systemProperty("rova.audit.captures", captures)
    systemProperty("rova.audit.wire", wire)
    maxHeapSize = "2g"
    testLogging {
        events("failed")
        showStandardStreams = false
        exceptionFormat = org.gradle.api.tasks.testing.logging.TestExceptionFormat.SHORT
    }
}
