package com.rova.audit.e

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonElement
import java.io.File

/** Agent E harness helpers. Audit tooling only; not application code. */
object AuditSupport {
    val outDir: File by lazy {
        File(System.getProperty("rova.audit.out") ?: error("rova.audit.out not set")).also { it.mkdirs() }
    }

    val capturesFile: File?
        get() = System.getProperty("rova.audit.captures")?.takeIf { it.isNotBlank() }?.let(::File)?.takeIf { it.isFile }

    private val pretty = Json { prettyPrint = true }

    fun write(name: String, element: JsonElement) {
        File(outDir, name).writeText(pretty.encodeToString(JsonElement.serializer(), element))
    }

    /** Placeholder ids the Python replay replaces with real fixture ids. */
    object Ids {
        const val D1 = "00000000-0000-4000-8000-0000000000d1"
        const val D2 = "00000000-0000-4000-8000-0000000000d2"
        const val D4 = "00000000-0000-4000-8000-0000000000d4"
        const val PLACE = "00000000-0000-4000-8000-0000000000a1"
        const val REPORT = "00000000-0000-4000-8000-0000000000b1"
        const val ALERT = "00000000-0000-4000-8000-0000000000c1"
        const val FOOTPRINT = "00000000-0000-4000-8000-0000000000e1"
        const val OTHER_FOOTPRINT = "00000000-0000-4000-8000-0000000000e2"
        const val NOTIFICATION = "00000000-0000-4000-8000-0000000000f1"
        const val APPLICATION = "00000000-0000-4000-8000-0000000000aa"
        const val REGION = "00000000-0000-4000-8000-0000000000ab"
        const val MEDIA = "00000000-0000-4000-8000-0000000000ac"
        const val MEDIA_LA = "00000000-0000-4000-8000-0000000000ad"
        const val EVENT = "00000000-0000-4000-8000-0000000000ae"
    }
}
