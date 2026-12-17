package com.rova.core.demo

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import com.rova.core.demo.accounts.DemoAccounts
import com.rova.core.demo.backend.DemoBackend
import com.rova.core.demo.backend.DemoBackendConfig
import com.rova.core.demo.backend.DemoBackendInterceptor
import com.rova.core.demo.backend.DemoContext
import com.rova.core.demo.backend.wire.DemoJson
import com.rova.core.demo.data.DemoDatabase
import com.rova.core.demo.maps.AndroidDemoAssetSource
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import okhttp3.Headers
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import java.io.Closeable
import java.time.Clock
import java.time.Duration
import java.time.Instant
import java.time.ZoneId
import java.time.ZoneOffset
import javax.inject.Provider

/** A controllable clock for expiry and determinism tests. */
class MutableClock(var instant: Instant) : Clock() {
    override fun getZone(): ZoneId = ZoneOffset.UTC
    override fun withZone(zone: ZoneId?): Clock = this
    override fun instant(): Instant = instant
    fun advance(d: Duration) {
        instant = instant.plus(d)
    }
}

/** Saturday 19 December 2026, 17:00 IST: peak season, weekend, late afternoon. */
val BUSY_SATURDAY: Instant = Instant.parse("2026-12-19T11:30:00Z")

data class Res(val code: Int, val body: String, val headers: Headers) {
    val json: JsonObject get() = DemoJson.parseToJsonElement(body).jsonObject
    val element: JsonElement get() = DemoJson.parseToJsonElement(body)
    fun str(key: String): String = json.getValue(key).jsonPrimitive.content
    val errorCode: String get() = str("code")
}

/**
 * The real demo backend (router, handlers, Room database, seeder, bundled assets) behind the real
 * OkHttp interceptor, with an in-memory database, a controllable clock and latency disabled.
 */
class DemoTestEnv(val clock: MutableClock = MutableClock(BUSY_SATURDAY)) : Closeable {
    val context: Context = ApplicationProvider.getApplicationContext()
    val db: DemoDatabase = DemoDatabase.inMemory(context)
    val assets = AndroidDemoAssetSource(context.assets)
    val ctx = DemoContext(db, clock, assets, mapServerUrl = null)
    val backend = DemoBackend(ctx)
    val client: OkHttpClient = OkHttpClient.Builder()
        .addInterceptor(DemoBackendInterceptor(Provider { backend }, DemoBackendConfig(latencyEnabled = false)))
        .build()

    fun call(method: String, path: String, token: String? = null, body: String? = null, headers: Map<String, String> = emptyMap()): Res {
        val url = "https://demo.rova.invalid$path"
        val requestBody = body?.toRequestBody("application/json".toMediaType())
            ?: if (method in setOf("POST", "PUT", "PATCH")) ByteArray(0).toRequestBody(null) else null
        val builder = Request.Builder().url(url).method(method, requestBody)
        token?.let { builder.header("Authorization", "Bearer $it") }
        headers.forEach { (k, v) -> builder.header(k, v) }
        client.newCall(builder.build()).execute().use { r ->
            return Res(r.code, r.body.string(), r.headers)
        }
    }

    fun signIn(accountId: String): String {
        val r = call("POST", "/api/v1/auth/google", body = """{"id_token":"${DemoAccounts.idTokenFor(accountId)}","device_label":"Robolectric"}""")
        check(r.code == 200) { "sign-in failed: ${r.code} ${r.body}" }
        return r.str("access_token")
    }

    override fun close() = db.close()

    companion object {
        const val PALOLEM = "de570000-0000-4000-8000-000000000001"
        const val PATNEM = "de570000-0000-4000-8000-000000000002"
        const val AGONDA = "de570000-0000-4000-8000-000000000003"
        const val COLA = "de570000-0000-4000-8000-000000000004"
        const val BUTTERFLY = "de570000-0000-4000-8000-000000000005"
        const val TALPONA = "de570000-0000-4000-8000-000000000006"
        const val GALGIBAGA = "de570000-0000-4000-8000-000000000007"
        const val CALANGUTE = "de570000-0000-4000-8000-000000000015"
        const val NETRAVALI = "de570000-0000-4000-8000-000000000027"
        const val CANACONA = "9a1ce000-0000-4000-8000-000000000004"
        const val SOUTH_GOA_REGION = "2716479d-b724-4ea7-8f23-228bbd5480da"
        const val NORTH_GOA_REGION = "5c1f0a9e-3b7d-4e62-9a85-1d4f6b2c8e37"
        val FREE = DemoAccounts.FREE_TRAVELLER.id
        val PLUS = DemoAccounts.PLUS_SUBSCRIBER.id
        val CREATOR = DemoAccounts.CREATOR.id
    }
}
