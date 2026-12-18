plugins {
    alias(libs.plugins.rova.android.feature)
}
android {
    namespace = "com.rova.feature.billing"
}
dependencies {
    implementation(project(":core:entitlements"))
    implementation(project(":core:session"))
    implementation(libs.play.billing.ktx)
    implementation(libs.androidx.compose.material.icons.extended)
}
