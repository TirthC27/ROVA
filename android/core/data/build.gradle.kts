plugins {
    alias(libs.plugins.rova.android.library)
    alias(libs.plugins.rova.android.hilt)
    alias(libs.plugins.kotlin.serialization)
}

android {
    namespace = "com.rova.core.data"
    // The shared Sprint 3 geofencing fixtures (copies of backend/tests/fixtures/geofencing).
    sourceSets.getByName("test").resources.srcDir("../location/src/test/resources")
}

dependencies {
    api(project(":core:common"))
    api(project(":core:model"))
    implementation(project(":core:network"))
    implementation(project(":core:database"))
    implementation(project(":core:datastore"))
    // Venue presence: grid cells, polygon checks and fix sources; native geofencing and fixes.
    implementation(project(":core:location"))
    implementation(libs.play.services.location)
    // OfflineManifestSource binding and OfflineRegionManager (account deletion), ADR-A278.
    implementation(project(":core:maps"))
    // Background replay of queued wishlist mutations and read receipts (ADR-A275).
    implementation(libs.androidx.work.runtime.ktx)
    testImplementation(project(":core:testing"))
    testImplementation(libs.okhttp.mockwebserver3)
    testImplementation(libs.androidx.work.testing)
}
