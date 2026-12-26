plugins {
    alias(libs.plugins.rova.android.library)
    alias(libs.plugins.rova.android.hilt)
}

android {
    namespace = "com.rova.core.location"
}

dependencies {
    api(project(":core:common"))
    api(project(":core:model"))
    implementation(libs.androidx.core.ktx)
    implementation(libs.play.services.location)
    implementation(libs.kotlinx.serialization.json)
    // Host tests use fakes only (no :core:testing, so a location test run compiles this module alone).
}
