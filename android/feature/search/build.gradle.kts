plugins {
    alias(libs.plugins.rova.android.feature)
}

android {
    namespace = "com.rova.feature.search"
}

dependencies {
    implementation(project(":core:location"))
}