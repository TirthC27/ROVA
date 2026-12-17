plugins {
    alias(libs.plugins.rova.android.library)
    alias(libs.plugins.rova.android.compose)
    alias(libs.plugins.rova.android.hilt)
    alias(libs.plugins.room)
}

android {
    namespace = "com.rova.core.maps"
}

// Offline map packages live in their own Room database owned by Lane D, so map package
// bookkeeping never conflicts with the general cache database in :core:database.
room {
    schemaDirectory("$projectDir/schemas")
}

dependencies {
    api(project(":core:common"))
    api(project(":core:model"))
    implementation(project(":core:designsystem"))
    implementation(libs.maplibre.android)
    implementation(libs.androidx.work.runtime.ktx)
    implementation(libs.androidx.room.runtime)
    implementation(libs.androidx.room.ktx)
    ksp(libs.androidx.room.compiler)
    testImplementation(project(":core:testing"))
    testImplementation(libs.androidx.work.testing)
    testImplementation(libs.okhttp.mockwebserver3)
}
