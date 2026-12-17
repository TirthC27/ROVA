plugins {
    alias(libs.plugins.rova.android.library)
    alias(libs.plugins.rova.android.hilt)
}

android {
    namespace = "com.rova.core.security"
}

dependencies {
    api(project(":core:common"))
    implementation(libs.tink.android)
    implementation(libs.androidx.datastore.preferences)

    androidTestImplementation(libs.kotlinx.coroutines.test)
}
