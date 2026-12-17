package com.rova.core.common

import com.rova.core.common.config.AppConfig
import com.rova.core.common.config.AppMode
import com.rova.core.common.config.BillingChannelKind
import com.rova.core.common.config.BuildEnvironment
import com.rova.core.common.config.DemoEnvironment
import com.rova.core.common.config.PushProviderKind
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.result.getOrNull
import com.rova.core.common.result.map
import com.rova.core.model.Freshness
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.net.URI
import java.time.Instant

class CommonTest {

    private fun config(mode: AppMode = AppMode.LIVE, apiBaseUrl: String? = null) = AppConfig(
        environment = BuildEnvironment.DEBUG,
        apiBaseUrl = apiBaseUrl,
        googleWebClientId = null,
        mapStyleUrl = null,
        terrainSourceUrl = null,
        billingChannel = BillingChannelKind.NONE,
        pushProvider = PushProviderKind.NONE,
        supportEmail = null,
        agencyContactEmail = null,
        versionName = "test",
        mode = mode,
    )

    @Test
    fun `live mode is the default and nothing is configured implicitly`() {
        val live = AppConfig(
            environment = BuildEnvironment.RELEASE,
            apiBaseUrl = null,
            googleWebClientId = null,
            mapStyleUrl = null,
            terrainSourceUrl = null,
            billingChannel = BillingChannelKind.NONE,
            pushProvider = PushProviderKind.NONE,
            supportEmail = null,
            agencyContactEmail = null,
            versionName = "test",
        )
        assertEquals(AppMode.LIVE, live.mode)
        assertFalse(live.isDemo)
        assertFalse(live.isApiConfigured)
        assertFalse(live.isGoogleSignInConfigured)
        assertFalse(live.isMapConfigured)
    }

    @Test
    fun `blank values count as not configured`() {
        assertFalse(config(apiBaseUrl = "  ").isApiConfigured)
        assertTrue(config(apiBaseUrl = "https://api.example.test/").isApiConfigured)
    }

    @Test
    fun `demo host uses the reserved invalid TLD so it can never reach a real server`() {
        val host = URI(DemoEnvironment.BASE_URL).host
        assertTrue(host.endsWith(".invalid"))
        assertEquals(host, URI(DemoEnvironment.MAP_STYLE_URL).host)
        assertTrue(config(mode = AppMode.DEMO).isDemo)
    }

    @Test
    fun `map keeps freshness and failures pass through`() {
        val freshness = Freshness(asOf = Instant.parse("2026-12-17T10:00:00Z"), validUntil = null)
        val mapped = DataResult.Success(2, freshness).map { it * 10 }
        assertEquals(DataResult.Success(20, freshness), mapped)
        assertEquals(20, mapped.getOrNull())

        val failure: DataResult<Int> = DataResult.Failure(RovaError.Offline)
        assertEquals(failure, failure.map { it * 10 })
        assertNull(failure.getOrNull())
    }

    @Test
    fun `freshness is stale only after validity ends`() {
        val asOf = Instant.parse("2026-12-17T10:00:00Z")
        val freshness = Freshness(asOf = asOf, validUntil = asOf.plusSeconds(600))
        assertFalse(freshness.isStaleAt(asOf.plusSeconds(599)))
        assertTrue(freshness.isStaleAt(asOf.plusSeconds(601)))
        assertFalse(Freshness.Unknown.isStaleAt(asOf))
    }
}
