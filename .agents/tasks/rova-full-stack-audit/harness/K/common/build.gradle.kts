// Agent K audit harness: compile :core:model and :core:common on a plain JVM and run :core:common's own tests.
plugins {
    kotlin("jvm") version "2.4.21"
    kotlin("plugin.serialization") version "2.4.21"
}

val androidRoot = providers.gradleProperty("rova.src").get() + "/android"

sourceSets {
    main {
        kotlin {
            srcDir("$androidRoot/core/model/src/main/kotlin")
            srcDir("$androidRoot/core/common/src/main/kotlin")
            // Needs android.* (same exclusion as the Agent E harness).
            exclude("**/network/ConnectivityMonitor.kt")
        }
    }
    test {
        kotlin { srcDir("$androidRoot/core/common/src/test/kotlin") }
    }
}

dependencies {
    implementation("org.jetbrains.kotlinx:kotlinx-serialization-json:1.13.0")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-core:1.11.0")
    implementation("javax.inject:javax.inject:1")
    implementation("com.google.dagger:dagger:2.61")
    implementation("com.google.dagger:hilt-core:2.61")
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.jetbrains.kotlinx:kotlinx-coroutines-test:1.11.0")
}
