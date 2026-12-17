pluginManagement {
    includeBuild("build-logic")
    repositories {
        google {
            content {
                includeGroupByRegex("com\\.android.*")
                includeGroupByRegex("com\\.google.*")
                includeGroupByRegex("androidx.*")
            }
        }
        mavenCentral()
        gradlePluginPortal()
    }
}

plugins {
    id("org.gradle.toolchains.foojay-resolver-convention") version "1.0.0"
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google {
            content {
                includeGroupByRegex("com\\.android.*")
                includeGroupByRegex("com\\.google.*")
                includeGroupByRegex("androidx.*")
            }
        }
        mavenCentral()
    }
}

rootProject.name = "rova-android"

include(":app")

// Core modules (shared infrastructure). Ownership: docs/android/MODULE_OWNERSHIP.md
include(":core:common")
include(":core:model")
include(":core:data")
include(":core:navigation")
include(":core:designsystem")
include(":core:ui")
include(":core:brand")
include(":core:network")
include(":core:database")
include(":core:datastore")
include(":core:security")
include(":core:session")
include(":core:entitlements")
include(":core:location")
include(":core:maps")
include(":core:testing")
// Demo-mode backend, seed data and simulated providers. Demo flavour only (ADR-A013).
include(":core:demo")

// Feature modules (approved product scope only; see docs/android/EXCLUDED_FEATURES_CHECKLIST.md)
include(":feature:onboarding")
include(":feature:auth")
include(":feature:setup")
include(":feature:explore")
include(":feature:localawareness")
include(":feature:search")
include(":feature:footprints")
include(":feature:destination")
include(":feature:quietnearby")
include(":feature:offlinemaps")
include(":feature:terrain")
include(":feature:profile")
include(":feature:wishlist")
include(":feature:notifications")
include(":feature:settings")
include(":feature:support")
include(":feature:plus")
include(":feature:billing")
include(":feature:hiddengems")
include(":feature:creator")
