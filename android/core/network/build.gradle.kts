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
    // Test-only YAML parser for the OpenAPI conformance tests.
    testImplementation(libs.snakeyaml)
}

/*
 * Contract pin (Tasks 4 and 7, ADR-A012, ADR-A201). The canonical ../contracts/openapi.yaml is
 * published by Kiro Cloud; there is no Android draft. Unit tests read the pinned contract, so they
 * depend on the pin check and are re-run when the contract or the pin changes.
 */
val repositoryRootDir: File = rootDir.parentFile
val canonicalContractFile = File(repositoryRootDir, "contracts/openapi.yaml")
val contractPinFile = rootProject.file("contract/CONTRACT_PIN")

val verifyContractPin = tasks.register<VerifyContractPinTask>("verifyContractPin") {
    group = "verification"
    description = "Checks android/contract/CONTRACT_PIN against the canonical contracts/openapi.yaml."
    repositoryRoot.set(repositoryRootDir.absolutePath)
    canonicalContract.set(canonicalContractFile)
    pinFile.set(contractPinFile)
}

tasks.named("check") { dependsOn(verifyContractPin) }

tasks.withType<Test>().configureEach {
    dependsOn(verifyContractPin)
    systemProperty("rova.repoRoot", repositoryRootDir.absolutePath)
    inputs.files(canonicalContractFile, contractPinFile)
        .withPropertyName("rovaContract")
        .withPathSensitivity(PathSensitivity.RELATIVE)
}
