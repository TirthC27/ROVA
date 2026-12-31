plugins {
    alias(libs.plugins.rova.android.library)
    alias(libs.plugins.rova.android.compose)
    alias(libs.plugins.rova.android.hilt)
}

android {
    namespace = "com.rova.core.ui"
}

// Shared feature-level UI: the main-tab header (brand, notifications bell, profile avatar)
// and the standard UiState renderer. Owner: Lane A. Features depend on this through the
// rova.android.feature convention, so every tab uses the same header and state copy.
dependencies {
    api(project(":core:common"))
    api(project(":core:designsystem"))
    implementation(project(":core:brand"))
    implementation(project(":core:data"))
    implementation(project(":core:network"))
    implementation(libs.androidx.activity.compose)
    implementation(libs.coil.compose)
    implementation("androidx.exifinterface:exifinterface:1.4.2")
    implementation(project(":core:session"))
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.hilt.navigation.compose)
    testImplementation(project(":core:testing"))
}
