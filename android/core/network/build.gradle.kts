import com.rova.buildlogic.VerifyContractPinTask

plugins {
    alias(libs.plugins.rova.android.library)
    alias(libs.plugins.rova.android.hilt)
    alias(libs.plugins.kotlin.serialization)
}

android {
    namespace = "com.rova.core.network"
}

dependencies {
    api(project(":core:common"))
    api(project(":core:model"))
    api(libs.kotlinx.serialization.json)
    api(libs.retrofit)
    api(libs.okhttp)
    implementation(libs.retrofit.kotlinx.serialization)

    testImplementation(libs.okhttp.mockwebserver3)
    testImplementation(libs.snakeyaml)
}

/*
 * Contract pin (Task 4, ADR-A201). Source order: the canonical ../contracts/openapi.yaml
 * (Kiro Cloud) when present, otherwise the temporary Android draft. The unit tests read the
 * pinned contract, so they depend on the pin check.
 */
val repositoryRootDir: File = rootDir.parentFile
val canonicalContractFile = File(repositoryRootDir, "contracts/openapi.yaml")
val draftContractFile = rootProject.file("contract/openapi.android-draft.yaml")
val contractPinFile = rootProject.file("contract/CONTRACT_PIN")

val verifyContractPin = tasks.register<VerifyContractPinTask>("verifyContractPin") {
    group = "verification"
    description = "Checks android/contract/CONTRACT_PIN against the canonical contract or the Android draft."
    repositoryRoot.set(repositoryRootDir.absolutePath)
    canonicalContract.set(canonicalContractFile)
    draftContract.set(draftContractFile)
    pinFile.set(contractPinFile)
}

tasks.named("check") { dependsOn(verifyContractPin) }

tasks.withType<Test>().configureEach {
    dependsOn(verifyContractPin)
    systemProperty("rova.repoRoot", repositoryRootDir.absolutePath)
    inputs.files(canonicalContractFile, draftContractFile, contractPinFile)
        .withPropertyName("rovaContract")
        .withPathSensitivity(PathSensitivity.RELATIVE)
}
