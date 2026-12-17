plugins {
    `kotlin-dsl`
}

group = "com.rova.buildlogic"

// Keep build outputs out of OneDrive-synced folders (see docs/android/ENVIRONMENT_SETUP.md).
if (rootDir.absolutePath.contains("OneDrive", ignoreCase = true)) {
    System.getenv("LOCALAPPDATA")?.let { local ->
        layout.buildDirectory.set(file("$local/rova-android-build/build-logic/convention"))
    }
}

// Build logic runs on the Gradle daemon JVM (JDK 21, gradle/gradle-daemon-jvm.properties).
java {
    sourceCompatibility = JavaVersion.VERSION_21
    targetCompatibility = JavaVersion.VERSION_21
}

dependencies {
    // Only AGP is needed at compile time. Kotlin/Compose/KSP/Hilt plugins are applied by ID
    // so build-logic never compiles against a newer Kotlin metadata version than Gradle embeds.
    compileOnly(libs.android.gradlePlugin)
}

tasks {
    validatePlugins {
        enableStricterValidation = true
        failOnWarning = true
    }
}

gradlePlugin {
    plugins {
        register("rovaRoot") {
            id = "rova.root"
            implementationClass = "RovaRootConventionPlugin"
        }
        register("androidApplication") {
            id = "rova.android.application"
            implementationClass = "AndroidApplicationConventionPlugin"
        }
        register("androidLibrary") {
            id = "rova.android.library"
            implementationClass = "AndroidLibraryConventionPlugin"
        }
        register("androidCompose") {
            id = "rova.android.compose"
            implementationClass = "AndroidComposeConventionPlugin"
        }
        register("androidFeature") {
            id = "rova.android.feature"
            implementationClass = "AndroidFeatureConventionPlugin"
        }
        register("androidHilt") {
            id = "rova.android.hilt"
            implementationClass = "AndroidHiltConventionPlugin"
        }
    }
}
