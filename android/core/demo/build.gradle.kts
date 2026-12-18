plugins {
    alias(libs.plugins.rova.android.library)
    alias(libs.plugins.rova.android.hilt)
}

android {
    namespace = "com.rova.core.demo"
}

/*
 * DEMO MODE ONLY (ADR-A013, ADR-A415). Demo-only providers for the demo flavour, which talks to
 * Kiro Cloud's demo backend (docs/HANDOVER_KIRO_LOCAL.md):
 *  - demo test-account directory (GET /environment, sign-in through POST /auth/demo),
 *  - simulated billing channel (demo purchase tokens verified by POST /billing/verify),
 *  - simulated Goa location (switchable to the device location) and demo controls.
 * The earlier in-app demo backend (contract 0.2.0) is preserved at git tag
 * android/embedded-demo-backend-0.2.0 and is no longer built.
 * Only :app's demo flavour may depend on this module (module-graph rule); no demo release exists.
 */
dependencies {
    api(project(":core:common"))
    api(project(":core:model"))
    implementation(project(":core:data"))
    implementation(project(":core:session"))
    implementation(project(":core:entitlements"))
    implementation(project(":core:location"))
}
