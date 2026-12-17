plugins {
    alias(libs.plugins.rova.android.feature)
}

android {
    namespace = "com.rova.feature.terrain"
}

dependencies {
    implementation(project(":core:maps"))
    implementation(project(":core:entitlements"))
}