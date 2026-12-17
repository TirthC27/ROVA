plugins {
    alias(libs.plugins.rova.android.feature)
}

android {
    namespace = "com.rova.feature.quietnearby"
}

dependencies {
    implementation(project(":core:brand"))
    implementation(project(":core:maps"))
    implementation(project(":core:location"))
    implementation(project(":core:entitlements"))
    implementation(project(":core:session"))
    implementation(libs.coil.compose)
}