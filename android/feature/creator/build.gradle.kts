plugins {
    alias(libs.plugins.rova.android.feature)
}
android {
    namespace = "com.rova.feature.creator"
}
tasks.withType<Test>().configureEach {
    // The artwork tests paint whole screens with native graphics.
    maxHeapSize = "2g"
}
dependencies {
    implementation(project(":core:brand"))
    implementation(project(":core:session"))
    implementation(project(":core:entitlements"))
}
