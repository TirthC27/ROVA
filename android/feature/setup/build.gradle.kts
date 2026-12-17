plugins {
    alias(libs.plugins.rova.android.feature)
}

android {
    namespace = "com.rova.feature.setup"
}

dependencies {
    implementation(project(":core:brand"))
    implementation(project(":core:location"))
    implementation(project(":core:session"))
}