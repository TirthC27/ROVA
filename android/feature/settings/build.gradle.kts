plugins {
    alias(libs.plugins.rova.android.feature)
}

android {
    namespace = "com.rova.feature.settings"
}

dependencies {
    implementation(project(":core:session"))
    implementation(project(":core:location"))
    implementation(project(":core:brand"))
}