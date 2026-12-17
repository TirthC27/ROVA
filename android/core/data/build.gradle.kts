plugins {
    alias(libs.plugins.rova.android.library)
    alias(libs.plugins.rova.android.hilt)
}

android {
    namespace = "com.rova.core.data"
}

dependencies {
    api(project(":core:common"))
    api(project(":core:model"))
    implementation(project(":core:network"))
    implementation(project(":core:database"))
    implementation(project(":core:datastore"))
    // OfflineManifestSource binding and OfflineRegionManager (account deletion), ADR-A278.
    implementation(project(":core:maps"))
    // Background replay of queued wishlist mutations and read receipts (ADR-A275).
    implementation(libs.androidx.work.runtime.ktx)
    testImplementation(project(":core:testing"))
    testImplementation(libs.okhttp.mockwebserver3)
    testImplementation(libs.androidx.work.testing)
}
