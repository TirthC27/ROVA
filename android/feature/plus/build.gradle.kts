plugins {
    alias(libs.plugins.rova.android.feature)
}

android {
    namespace = "com.rova.feature.plus"
}

dependencies {
    implementation(project(":core:brand"))
    implementation(project(":core:entitlements"))
    implementation(project(":core:session"))
}