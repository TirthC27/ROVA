plugins {
    alias(libs.plugins.rova.android.feature)
}

android {
    namespace = "com.rova.feature.wishlist"
}

dependencies {
    implementation(libs.coil.compose)
}