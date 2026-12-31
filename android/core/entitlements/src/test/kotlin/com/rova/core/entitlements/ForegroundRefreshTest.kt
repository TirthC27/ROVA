package com.rova.core.entitlements

import com.rova.core.database.cache.CacheStore
import com.rova.core.network.dto.EntitlementsResponseDto
import com.rova.core.network.dto.FeaturesDto
import com.rova.core.network.dto.TierDto
import com.rova.core.network.service.BillingService
import com.rova.core.session.SessionRepository
import com.rova.core.session.SessionState
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.cancel
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import org.junit.Assert.assertEquals
import org.junit.Test
import retrofit2.Response
import java.lang.reflect.Proxy
import java.time.Instant

/** NET-09: a quick return to the app does not refetch the entitlements. */
class ForegroundRefreshTest {

    private var now = Instant.parse("2026-12-18T10:00:00Z")
    private var requests = 0
    private val foreground = MutableSharedFlow<Unit>(extraBufferCapacity = 4)

    private inline fun <reified T> fake(crossinline call: (String) -> Any?): T =
        Proxy.newProxyInstance(T::class.java.classLoader, arrayOf(T::class.java)) { _, method, _ -> call(method.name) } as T

    @Test
    fun `foreground refetches only after five minutes`() {
        val state = MutableStateFlow<SessionState>(SessionState.SignedIn("u1", "Asha", null))
        val session = fake<SessionRepository> { if (it == "getState") state else null }
        val billing = fake<BillingService> { name ->
            check(name == "getEntitlements")
            requests++
            Response.success(
                EntitlementsResponseDto(
                    tier = TierDto.FREE, plusUntil = null,
                    features = FeaturesDto(hiddenGems = false, terrain3d = false, crowdPredictions = false),
                    entitlements = emptyList(), offlineProof = null, offlineValidUntil = null,
                    asOf = "2026-12-18T10:00:00Z", simulated = false,
                ),
            )
        }
        val scope = CoroutineScope(Dispatchers.Unconfined + Job())
        val signal = object : AppForegroundSignal {
            override val foregrounded: Flow<Unit> = foreground
        }
        try {
            DefaultPlusGate(session, billing, EntitlementsCache(fake<CacheStore> { null }), signal, scope) { now }
            assertEquals("sign-in fetch", 1, requests)

            now = now.plusSeconds(299)
            foreground.tryEmit(Unit)
            assertEquals(1, requests)

            now = now.plusSeconds(1)
            foreground.tryEmit(Unit)
            assertEquals(2, requests)
        } finally {
            scope.cancel()
        }
    }
}
