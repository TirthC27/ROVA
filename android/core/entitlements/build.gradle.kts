plugins {
    alias(libs.plugins.rova.android.library)
    alias(libs.plugins.rova.android.hilt)
    alias(libs.plugins.kotlin.serialization)
}
android {
    namespace = "com.rova.core.entitlements"
}
dependencies {
    api(project(":core:common"))
    api(project(":core:model"))
    implementation(project(":core:network"))
    implementation(project(":core:datastore"))
    implementation(project(":core:session"))
    // CacheStore (generic documents table) for the offline proof; no schema change (ADR-A255).
    implementation(project(":core:database"))
    // Ed25519Verify for the offline entitlement proof (ADR-B009).
    implementation(libs.tink.android)
    // ProcessLifecycleOwner: refresh entitlements when the app returns to the foreground.
    implementation(libs.androidx.lifecycle.process)
    testImplementation(libs.okhttp.mockwebserver3)
}
