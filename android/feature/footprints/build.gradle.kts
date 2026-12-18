plugins {
    alias(libs.plugins.rova.android.feature)
}

android {
    namespace = "com.rova.feature.footprints"
}

dependencies {
    implementation(project(":core:session"))
    implementation(project(":core:location"))
    implementation(libs.coil.compose)
}
