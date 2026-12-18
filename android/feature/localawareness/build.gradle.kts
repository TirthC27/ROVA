plugins {
    alias(libs.plugins.rova.android.feature)
}

android {
    namespace = "com.rova.feature.localawareness"
}

dependencies {
    implementation(project(":core:location"))
    implementation(project(":core:entitlements"))
    implementation(project(":core:session"))
    implementation(libs.coil.compose)
}
