plugins {
    alias(libs.plugins.rova.android.library)
    alias(libs.plugins.rova.android.hilt)
}

android {
    namespace = "com.rova.core.testing"
}

// Test doubles, fixtures and contract stubs. Reachable only from debug/test configurations
// (enforced by enforceModuleGraphRules and by the release APK scan, Task 32).
dependencies {
    api(project(":core:common"))
    api(project(":core:model"))
    api(project(":core:data"))
    api(project(":core:session"))
    api(project(":core:entitlements"))
    api(project(":core:location"))
    api(project(":core:maps"))
    api(project(":core:network"))
    api(libs.junit4)
    api(libs.kotlinx.coroutines.test)
    api(libs.turbine)
    api(libs.androidx.test.core)
    api(libs.robolectric)
    api(libs.hilt.android.testing)
}
