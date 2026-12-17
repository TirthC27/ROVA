plugins {
    alias(libs.plugins.rova.android.library)
    alias(libs.plugins.rova.android.compose)
}

android {
    namespace = "com.rova.core.brand"
}

dependencies {
    implementation(project(":core:designsystem"))
}
