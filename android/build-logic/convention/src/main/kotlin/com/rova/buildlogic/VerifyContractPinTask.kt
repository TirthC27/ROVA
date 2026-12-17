package com.rova.buildlogic

import org.gradle.api.DefaultTask
import org.gradle.api.GradleException
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Internal
import org.gradle.api.tasks.TaskAction
import java.io.File
import java.security.MessageDigest

/**
 * Verifies `android/contract/CONTRACT_PIN` against the canonical contract `contracts/openapi.yaml`
 * published by Kiro Cloud (ADR-A008, ADR-A012, ADR-A201). There is no Android draft any more.
 *
 * The task fails when the contract is missing, or when the pin names a different source, a
 * different `info.version`, or a different SHA-256. The hash is computed over the file bytes with
 * CRLF normalised to LF, so a Windows checkout with `core.autocrlf=true` produces the same value as
 * `sha256sum` on Linux and as `contracts/openapi.sha256`.
 *
 * The task has no outputs on purpose, so it always runs and always prints what it checked.
 */
abstract class VerifyContractPinTask : DefaultTask() {

    /** Absolute path of the repository root (the parent of `android/`). */
    @get:Internal
    abstract val repositoryRoot: Property<String>

    @get:Internal
    abstract val canonicalContract: RegularFileProperty

    @get:Internal
    abstract val pinFile: RegularFileProperty

    @TaskAction
    fun verify() {
        val root = File(repositoryRoot.get())
        val source = canonicalContract.get().asFile
        val pin = pinFile.get().asFile
        val sourcePath = source.relativeTo(root).invariantPath()

        if (!source.isFile) {
            throw GradleException("Canonical contract $sourcePath not found. Android never creates or edits it.")
        }
        val actualSha = sha256Normalized(source)
        val actualVersion = infoVersion(source.readText())
        logger.lifecycle("Contract source: $sourcePath, version $actualVersion, sha256 $actualSha")

        if (!pin.isFile) {
            throw GradleException(
                "Missing ${pin.relativeTo(root).invariantPath()}. Create it with:\n" +
                    "source=../$sourcePath\nversion=$actualVersion\nsha256=$actualSha",
            )
        }
        val pinned = parsePin(pin.readText())
        val expectedSource = "../$sourcePath"
        val problems = mutableListOf<String>()
        if (pinned["source"] != expectedSource) {
            problems += "Pinned source '${pinned["source"]}' is not '$expectedSource'."
        }
        if (pinned["version"] != actualVersion) {
            problems += "Pinned version '${pinned["version"]}' does not match info.version '$actualVersion'."
        }
        if (pinned["sha256"] != actualSha) {
            problems += "Pinned sha256 '${pinned["sha256"]}' does not match computed '$actualSha'."
        }
        if (problems.isNotEmpty()) {
            throw GradleException(
                "Contract pin check failed for $sourcePath:\n" + problems.joinToString("\n") { " - $it" } +
                    "\nIf Kiro Cloud published a new version, follow the re-pin steps in " +
                    "docs/android/CONTRACT_COORDINATION.md and update android/contract/CONTRACT_PIN in the same commit.",
            )
        }
        logger.lifecycle("Contract pin OK.")
    }

    private fun File.invariantPath(): String = path.replace(File.separatorChar, '/')

    internal companion object {
        private val INFO_VERSION = Regex("""(?m)^info:\s*\n(?:[ \t]+.*\n|\s*\n)*?[ \t]{2}version:\s*['"]?([^'"\s#]+)""")

        fun sha256Normalized(file: File): String {
            val bytes = file.readBytes()
            val normalized = java.io.ByteArrayOutputStream(bytes.size)
            var i = 0
            while (i < bytes.size) {
                val b = bytes[i]
                if (b == '\r'.code.toByte() && i + 1 < bytes.size && bytes[i + 1] == '\n'.code.toByte()) {
                    i++
                    continue
                }
                normalized.write(b.toInt())
                i++
            }
            return MessageDigest.getInstance("SHA-256").digest(normalized.toByteArray())
                .joinToString("") { "%02x".format(it) }
        }

        fun infoVersion(yaml: String): String =
            INFO_VERSION.find(yaml.replace("\r\n", "\n"))?.groupValues?.get(1)
                ?: throw GradleException("Could not read info.version from the contract.")

        fun parsePin(text: String): Map<String, String> = text.lineSequence()
            .map { it.trim() }
            .filter { it.isNotEmpty() && !it.startsWith("#") && it.contains('=') }
            .associate { line -> line.substringBefore('=').trim() to line.substringAfter('=').trim() }
    }
}
