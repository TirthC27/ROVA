// Agent G audit harness (not application code). Same toolchain and pinned versions as Agent E's contract harness:
// compiles the audited Android :core:model, :core:common and :core:network sources on a plain Kotlin/JVM (no Android
// SDK) and runs Agent G's live-server tests, which drive the production OkHttp/Retrofit stack against the audited
// FastAPI app running on 127.0.0.1 in the same tool call.
plugins {
    kotlin("jvm") version "2.4.21"
    kotlin("plugin.serialization") version "2.4.21"
}

val src: String = providers.gradleProperty("rova.src").get()
val auditOut: String = providers.gradleProperty("rova.audit.out").get()
val session: String = providers.gradleProperty("rova.g.session").getOrElse("")
val androidRoot = "$src/android"

sourceSets {
    main {
        kotlin {
            srcDir("$androidRoot/core/model/src/main/kotlin")
            srcDir("$androidRoot/core/common/src/main/kotlin")
            srcDir("$androidRoot/core/network/src/main/kotlin")
            exclude("**/di/NetworkModule.kt", "**/network/ConnectivityMonitor.kt")
        }
    }
    test {
        kotlin {
            // Only the repository's TestApi helper is needed (it builds the production client stack).
            srcDir("$androidRoot/core/network/src/test/kotlin/com/rova/core/network/testing")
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
    implementation("javax.inject:javax.inject:1")
    implementation("com.google.dagger:dagger:2.61")
    implementation("com.google.dagger:hilt-core:2.61")

    testImplementation("junit:junit:4.13.2")
    testImplementation("com.squareup.okhttp3:mockwebserver3:5.5.1")
    testImplementation("org.jetbrains.kotlinx:kotlinx-coroutines-test:1.11.0")
}

tasks.test {
    ignoreFailures = true
    systemProperty("rova.audit.out", auditOut)
    systemProperty("rova.g.session", session)
    maxHeapSize = "2g"
    filter { includeTestsMatching("com.rova.audit.g.*") }
    testLogging {
        events("failed")
        exceptionFormat = org.gradle.api.tasks.testing.logging.TestExceptionFormat.SHORT
    }
}
