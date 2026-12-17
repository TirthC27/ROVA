plugins {
    alias(libs.plugins.rova.android.feature)
}

android {
    namespace = "com.rova.feature.onboarding"
}

dependencies {
    implementation(project(":core:brand"))
}