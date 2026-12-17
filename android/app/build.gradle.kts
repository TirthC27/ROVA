import java.util.Properties

plugins {
    alias(libs.plugins.rova.android.application)
    alias(libs.plugins.rova.android.compose)
    alias(libs.plugins.rova.android.hilt)
    alias(libs.plugins.kotlin.serialization)
}

/*
 * Build-time configuration (see ../config.template.properties). Resolution order:
 *   1. Gradle property   -Prova.<key>=value
 *   2. Environment var   ROVA_<KEY> (dots -> underscores, upper-case)
 *   3. config.local.properties (gitignored)
 * Missing values become empty strings, which the app treats as "not configured".
 */
val localConfig = Properties().apply {
    val file = rootProject.file("config.local.properties")
    if (file.exists()) file.inputStream().use { load(it) }
}

fun rovaConfig(key: String): String {
    val fullKey = "rova.$key"
    return providers.gradleProperty(fullKey).orNull
        ?: providers.environmentVariable("ROVA_" + key.uppercase().replace('.', '_')).orNull
        ?: localConfig.getProperty(fullKey)
        ?: ""
}

fun quoted(value: String): String = "\"" + value.replace("\\", "\\\\").replace("\"", "\\\"") + "\""

android {
    namespace = "com.rova.app"

    defaultConfig {
        // Interim application ID; must be confirmed by the owner before any Play Console upload
        // (docs/BLOCKERS.md A-RELEASE-01).
        applicationId = "com.rova.app"
        versionCode = 1
        versionName = "0.1.0"

        buildConfigField("String", "GOOGLE_WEB_CLIENT_ID", quoted(rovaConfig("auth.googleWebClientId")))
        buildConfigField("String", "MAP_STYLE_URL", quoted(rovaConfig("maps.styleUrl")))
        buildConfigField("String", "TERRAIN_SOURCE_URL", quoted(rovaConfig("maps.terrainSourceUrl")))
        buildConfigField("String", "BILLING_CHANNEL", quoted(rovaConfig("billing.channel").ifBlank { "none" }))
        buildConfigField("String", "PUSH_PROVIDER", quoted(rovaConfig("push.provider").ifBlank { "none" }))
        buildConfigField("String", "SUPPORT_EMAIL", quoted(rovaConfig("contact.supportEmail")))
        buildConfigField("String", "AGENCY_EMAIL", quoted(rovaConfig("contact.agencyEmail")))
        buildConfigField("String", "APP_MODE", quoted("LIVE"))
        // Optional dev map server for demo downloads over the network (ADR-A014). Empty = bundled.
        buildConfigField("String", "DEMO_MAP_SERVER_URL", quoted(""))
    }

    // ADR-A013: strictly separated environments. demo is the default for owner testing.
    flavorDimensions += "mode"
    productFlavors {
        create("demo") {
            dimension = "mode"
            isDefault = true
            applicationIdSuffix = ".demo"
            versionNameSuffix = "-demo"
            buildConfigField("String", "APP_MODE", quoted("DEMO"))
            buildConfigField("String", "DEMO_MAP_SERVER_URL", quoted(rovaConfig("demo.mapServerUrl")))
        }
        create("live") {
            dimension = "mode"
            buildConfigField("String", "APP_MODE", quoted("LIVE"))
        }
    }

    buildFeatures {
        buildConfig = true
    }

    buildTypes {
        debug {
            isDefault = true
            applicationIdSuffix = ".debug"
            versionNameSuffix = "-debug"
            buildConfigField("String", "ROVA_ENVIRONMENT", quoted("DEBUG"))
            buildConfigField("String", "API_BASE_URL", quoted(rovaConfig("api.baseUrl.debug")))
        }
        create("staging") {
            initWith(getByName("debug"))
            applicationIdSuffix = ".staging"
            versionNameSuffix = "-staging"
            // Libraries only publish debug/release; staging consumes release library variants so
            // no debug-only fixtures or dev hosts reach a staging build.
            matchingFallbacks += listOf("release")
            buildConfigField("String", "ROVA_ENVIRONMENT", quoted("STAGING"))
            buildConfigField("String", "API_BASE_URL", quoted(rovaConfig("api.baseUrl.staging")))
        }
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
            buildConfigField("String", "ROVA_ENVIRONMENT", quoted("RELEASE"))
            // No production default. Production endpoints require owner approval.
            buildConfigField("String", "API_BASE_URL", quoted(rovaConfig("api.baseUrl.release")))
        }
    }
}

// Demo exists only as demoDebug: no demo staging or release build can be produced (ADR-A013).
androidComponents {
    beforeVariants { variant ->
        if (variant.productFlavors.any { it.second == "demo" } && variant.buildType != "debug") {
            variant.enable = false
        }
    }
}

dependencies {
    // DEMO MODE ONLY: in-app demo backend, Goa seed data, test accounts, simulated billing.
    "demoImplementation"(project(":core:demo"))

    implementation(project(":core:common"))
    implementation(project(":core:model"))
    implementation(project(":core:data"))
    implementation(project(":core:navigation"))
    implementation(project(":core:designsystem"))
    implementation(project(":core:brand"))
    implementation(project(":core:network"))
    implementation(project(":core:database"))
    implementation(project(":core:datastore"))
    implementation(project(":core:security"))
    implementation(project(":core:session"))
    implementation(project(":core:entitlements"))
    implementation(project(":core:location"))
    implementation(project(":core:maps"))

    implementation(project(":feature:onboarding"))
    implementation(project(":feature:auth"))
    implementation(project(":feature:setup"))
    implementation(project(":feature:explore"))
    implementation(project(":feature:localawareness"))
    implementation(project(":feature:search"))
    implementation(project(":feature:footprints"))
    implementation(project(":feature:destination"))
    implementation(project(":feature:quietnearby"))
    implementation(project(":feature:offlinemaps"))
    implementation(project(":feature:terrain"))
    implementation(project(":feature:profile"))
    implementation(project(":feature:wishlist"))
    implementation(project(":feature:notifications"))
    implementation(project(":feature:settings"))
    implementation(project(":feature:support"))
    implementation(project(":feature:plus"))
    implementation(project(":feature:billing"))
    implementation(project(":feature:hiddengems"))
    implementation(project(":feature:creator"))

    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.core.splashscreen)
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.navigation.compose)
    implementation(libs.androidx.hilt.navigation.compose)
    implementation(libs.androidx.profileinstaller)

    // Debug-only fixtures and diagnostics. Never on release/staging classpaths (enforced).
    debugImplementation(project(":core:testing"))

    testImplementation(project(":core:testing"))
    androidTestImplementation(project(":core:testing"))
    androidTestImplementation(libs.androidx.compose.ui.test.junit4)
}
