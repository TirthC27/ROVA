// Agent E audit harness (not application code). Compiles the audited Android :core:model, :core:common and
// :core:network sources on a plain Kotlin/JVM toolchain (no Android SDK) and runs:
//  - the repository's own :core:network unit tests (outside Gradle/AGP; an approximation of the real task),
//  - Agent E's descriptor dump, request recorder and backend-payload decoder.
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}

dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}

rootProject.name = "rova-audit-e-contract-harness"
