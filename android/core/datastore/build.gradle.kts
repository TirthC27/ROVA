plugins {
    alias(libs.plugins.rova.android.library)
    alias(libs.plugins.rova.android.hilt)
}

android {
    namespace = "com.rova.core.datastore"
}

dependencies {
    api(project(":core:common"))
    api(project(":core:model"))
    api(libs.androidx.datastore.preferences)
}
