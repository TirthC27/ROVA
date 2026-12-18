plugins {
    alias(libs.plugins.rova.android.feature)
}
android {
    namespace = "com.rova.feature.settings"
}
dependencies {
    implementation(project(":core:session"))
    implementation(project(":core:location"))
    implementation(project(":core:brand"))
    // Manage subscription: Plus users go to SubscriptionRoute, free users to PlusPlansRoute.
    implementation(project(":core:entitlements"))
    // FileProvider for sharing the data export.
    implementation(libs.androidx.core.ktx)
}
