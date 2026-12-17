plugins {
    alias(libs.plugins.rova.android.feature)
}

android {
    namespace = "com.rova.feature.footprints"
}

dependencies {
    implementation(project(":core:session"))
    implementation(libs.coil.compose)
}