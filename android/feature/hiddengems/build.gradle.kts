plugins {
    alias(libs.plugins.rova.android.feature)
}
android {
    namespace = "com.rova.feature.hiddengems"
}
dependencies {
    implementation(project(":core:entitlements"))
    implementation(project(":core:location"))
    implementation(libs.coil.compose)
    implementation(libs.androidx.compose.material.icons.extended)
}
