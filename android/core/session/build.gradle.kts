plugins {
    alias(libs.plugins.rova.android.library)
    alias(libs.plugins.rova.android.hilt)
}
android {
    namespace = "com.rova.core.session"
}
dependencies {
    api(project(":core:common"))
    api(project(":core:model"))
    implementation(project(":core:network"))
    implementation(project(":core:security"))
    implementation(project(":core:datastore"))
    // Tests run the production :core:network client against MockWebServer. JUnit, coroutines-test
    // and Turbine come from the library convention plugin.
    testImplementation(libs.okhttp.mockwebserver3)
}
