plugins {
    alias(libs.plugins.rova.android.feature)
}

android {
    namespace = "com.rova.feature.creator"
}

dependencies {
    implementation(project(":core:session"))
    implementation(project(":core:entitlements"))
}