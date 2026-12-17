plugins {
    alias(libs.plugins.rova.android.library)
    alias(libs.plugins.rova.android.hilt)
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
    testImplementation(project(":core:testing"))
}
