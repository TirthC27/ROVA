plugins {
    alias(libs.plugins.rova.android.feature)
}
android {
    namespace = "com.rova.feature.support"
}
dependencies {
    // Signed-in state decides whether the support form needs a contact email.
    implementation(project(":core:session"))
}
