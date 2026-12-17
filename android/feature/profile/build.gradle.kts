plugins {
    alias(libs.plugins.rova.android.feature)
}

android {
    namespace = "com.rova.feature.profile"
}

dependencies {
    implementation(project(":core:brand"))
    implementation(project(":core:session"))
    implementation(project(":core:entitlements"))
    implementation(libs.coil.compose)
}