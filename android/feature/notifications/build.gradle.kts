plugins {
    alias(libs.plugins.rova.android.feature)
}

android {
    namespace = "com.rova.feature.notifications"
}

dependencies {
    implementation(project(":core:session"))
}