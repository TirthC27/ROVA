plugins {
    alias(libs.plugins.rova.android.feature)
}

android {
    namespace = "com.rova.feature.explore"
}

dependencies {
    implementation(project(":core:brand"))
    implementation(project(":core:location"))
    implementation(project(":core:entitlements"))
    implementation(project(":core:session"))
    implementation(libs.coil.compose)
    // ReportDrawnWhen for time-to-full-display (ROADMAP P0-04); already packaged through :app.
    implementation(libs.androidx.activity.compose)
}