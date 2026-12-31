package com.rova.audit.e

import com.rova.audit.e.AuditSupport.Ids
import com.rova.core.model.AudienceRange
import com.rova.core.model.CreatorApplicationDraft
import com.rova.core.network.mapper.toDto
import com.rova.core.network.dto.AlertCreateDto
import com.rova.core.network.dto.AlertTriggerDto
import com.rova.core.network.dto.ApplicationCreateDto
import com.rova.core.network.dto.AudienceRangeDto
import com.rova.core.network.dto.BoundaryDetailDto
import com.rova.core.network.dto.CommunitySortDto
import com.rova.core.network.dto.ConsentPurposeDto
import com.rova.core.network.dto.ConsentUpdateDto
import com.rova.core.network.dto.DeleteAccountRequestDto
import com.rova.core.network.dto.DemoAccountKeyDto
import com.rova.core.network.dto.DemoSignInRequestDto
import com.rova.core.network.dto.ExperienceTagDto
import com.rova.core.network.dto.FlagReasonDto
import com.rova.core.network.dto.FlagRequestDto
import com.rova.core.network.dto.FootprintCreateDto
import com.rova.core.network.dto.FootprintFlagReasonDto
import com.rova.core.network.dto.FootprintFlagRequestDto
import com.rova.core.network.dto.FootprintUpdateDto
import com.rova.core.network.dto.GoogleSignInRequestDto
import com.rova.core.network.dto.LocalAwarenessCategoryDto
import com.rova.core.network.dto.LocalAwarenessCreateDto
import com.rova.core.network.dto.LocationAuthorizationUpdateDto
import com.rova.core.network.dto.MarketDto
import com.rova.core.network.dto.MeUpdateDto
import com.rova.core.network.dto.NotificationPrefsUpdateDto
import com.rova.core.network.dto.PatchField
import com.rova.core.network.dto.PaymentProviderDto
import com.rova.core.network.dto.PlanKindDto
import com.rova.core.network.dto.PreferencesUpdateDto
import com.rova.core.network.dto.PresenceAccuracyBandDto
import com.rova.core.network.dto.PresenceEventInDto
import com.rova.core.network.dto.PresenceEventTypeDto
import com.rova.core.network.dto.PushTokenInDto
import com.rova.core.network.dto.ReactionKindDto
import com.rova.core.network.dto.ReferralApplyDto
import com.rova.core.network.dto.RefreshRequestDto
import com.rova.core.network.dto.SearchTypeDto
import com.rova.core.network.dto.StickerDto
import com.rova.core.network.dto.SupportCategoryDto
import com.rova.core.network.dto.SupportCreateDto
import com.rova.core.network.dto.TravelThemeDto
import com.rova.core.network.dto.VerifyPurchaseRequestDto
import com.rova.core.network.dto.VoteRequestDto
import com.rova.core.network.service.AuthService
import com.rova.core.network.service.BillingService
import com.rova.core.network.service.CreatorService
import com.rova.core.network.service.CrowdService
import com.rova.core.network.service.EnvironmentService
import com.rova.core.network.service.ExploreService
import com.rova.core.network.service.FootprintsService
import com.rova.core.network.service.GeofenceService
import com.rova.core.network.service.LocalAwarenessService
import com.rova.core.network.service.MapsService
import com.rova.core.network.service.MediaService
import com.rova.core.network.service.NotificationsService
import com.rova.core.network.service.ProfileService
import com.rova.core.network.service.SessionService
import com.rova.core.network.service.SupportService
import com.rova.core.network.service.WishlistService
import com.rova.core.network.testing.FakeTokenSource
import com.rova.core.network.testing.TestApi
import kotlinx.coroutines.test.runTest
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import mockwebserver3.Dispatcher
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import mockwebserver3.RecordedRequest
import okhttp3.Headers.Companion.headersOf
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.toRequestBody
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Before
import org.junit.Test
import java.awt.image.BufferedImage
import java.io.ByteArrayOutputStream
import java.time.Instant
import java.time.temporal.ChronoUnit
import java.util.Base64
import java.util.Collections
import javax.imageio.ImageIO

/**
 * Records the exact HTTP requests the production Android client stack (RovaHttpClients, RovaRetrofit,
 * RovaJson, WireEnum converters, PatchField, Idempotency-Key interceptor) sends for each of the 78 Retrofit
 * operations. The Python replay (harness/E/backend/test_agente_replay.py) sends them to the real backend.
 * Arguments mirror what the app's repositories send (e.g. 3-decimal discovery coordinates, the app's consent
 * policy version "pending-b13").
 */
class RequestRecorderTest {
    private lateinit var server: MockWebServer
    private val recorded = Collections.synchronizedList(mutableListOf<RecordedRequest>())
    private val labels = mutableListOf<Pair<String, String>>()

    @Before
    fun setUp() {
        server = MockWebServer()
        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                recorded += request
                return MockResponse(code = 200, headers = headersOf("Content-Type", "application/json"), body = "{}")
            }
        }
        server.start()
    }

    @After
    fun tearDown() {
        server.close()
    }

    private suspend fun rec(operation: String, note: String = "", call: suspend () -> Any?) {
        val before = recorded.size
        runCatching { call() }
        check(recorded.size == before + 1) { "$operation sent ${recorded.size - before} requests" }
        labels += operation to note
    }

    private fun png(): ByteArray {
        val img = BufferedImage(100, 100, BufferedImage.TYPE_INT_RGB)
        val out = ByteArrayOutputStream()
        ImageIO.write(img, "png", out)
        return out.toByteArray()
    }

    @Test
    fun recordEveryOperation() = runTest {
        val api = TestApi(server.url("/").toString(), FakeTokenSource(initialToken = "AUDIT_ACCESS_TOKEN"))
        val auth = api.service<AuthService>()
        val env = api.service<EnvironmentService>()
        val media = api.service<MediaService>()
        val session = api.service<SessionService>()
        val profile = api.service<ProfileService>()
        val explore = api.service<ExploreService>()
        val la = api.service<LocalAwarenessService>()
        val geo = api.service<GeofenceService>()
        val crowd = api.service<CrowdService>()
        val maps = api.service<MapsService>()
        val wish = api.service<WishlistService>()
        val fp = api.service<FootprintsService>()
        val notif = api.service<NotificationsService>()
        val support = api.service<SupportService>()
        val billing = api.service<BillingService>()
        val creator = api.service<CreatorService>()
        val lat = 15.047
        val lon = 73.975
        val now = Instant.now().truncatedTo(ChronoUnit.SECONDS)
        val window = Instant.ofEpochSecond(now.epochSecond / 300 * 300).toString()

        rec("signInWithGoogle") { auth.signInWithGoogle(GoogleSignInRequestDto("AUDIT_ID_TOKEN")) }
        rec("refreshSession") { auth.refreshSession(RefreshRequestDto("AUDIT_REFRESH_TOKEN")) }
        rec("signInDemo") { auth.signInDemo(DemoSignInRequestDto(DemoAccountKeyDto.TRAVELLER)) }
        rec("getEnvironment") { env.getEnvironment() }
        rec("uploadPhoto") {
            // Same construction as core/ui ContributionMedia.kt:59.
            val file = MultipartBody.Part.createFormData("file", "photo", png().toRequestBody("image/png".toMediaType()))
            media.uploadPhoto(file, "footprint".toRequestBody("text/plain".toMediaType()))
        }
        rec("getPhoto") { media.getPhoto(Ids.MEDIA) }
        rec("getLocationAuthorization") { profile.getLocationAuthorization() }
        rec("setLocationAuthorization", "app setup/privacy flow version") {
            profile.setLocationAuthorization(LocationAuthorizationUpdateDto(true, "pending-b13"))
        }
        rec("setLocationAuthorization", "venue presence flow (server required version)") {
            profile.setLocationAuthorization(LocationAuthorizationUpdateDto(true, "AUDIT_REQUIRED_DISCLOSURE", age18OrOver = true))
        }
        rec("getMe") { profile.getMe() }
        rec("updateMe") { profile.updateMe(MeUpdateDto(displayName = PatchField.of("Asha K"), onboardingCompleted = PatchField.of(true))) }
        rec("getPreferences") { profile.getPreferences() }
        rec("updatePreferences") { profile.updatePreferences(PreferencesUpdateDto(travelTheme = PatchField.of(TravelThemeDto.BEACH))) }
        rec("updatePreferences", "explicit null clears travel_theme") {
            profile.updatePreferences(PreferencesUpdateDto(travelTheme = PatchField.of(null)))
        }
        rec("setConsent") { profile.setConsent(ConsentPurposeDto.COMMUNITY_SHARING, ConsentUpdateDto(true, "pending-b13")) }
        rec("exportMyData") { profile.exportMyData() }
        rec("getExplore") { explore.getExplore(lat = lat, lon = lon) }
        rec("getExplore", "manual area") { explore.getExplore(placeId = Ids.PLACE) }
        rec("getHiddenGems") { explore.getHiddenGems(lat = lat, lon = lon, limit = 20) }
        rec("listDestinations") { explore.listDestinations(lat = lat, lon = lon, radiusM = 15000, category = listOf("beach", "park"), limit = 20) }
        rec("listDestinations", "viewport bbox") { explore.listDestinations(bbox = "73.9,15,74.1,15.1", limit = 50) }
        rec("getDestinationBoundary") { explore.getDestinationBoundary(Ids.D4, detail = BoundaryDetailDto.SIMPLIFIED) }
        rec("getDestination") { explore.getDestination(Ids.D1) }
        rec("search") { explore.search("cola", lat = lat, lon = lon, type = SearchTypeDto.ALL, limit = 20) }
        rec("getLocalAwareness") { la.getLocalAwareness(placeId = Ids.PLACE, category = listOf("food", "transport"), limit = 20) }
        rec("createLocalAwarenessReport") {
            la.createLocalAwarenessReport(
                LocalAwarenessCreateDto(
                    category = LocalAwarenessCategoryDto.FOOD, title = "TEST tip", body = "TEST body", locationLabel = "Cola",
                    lat = 15.0469, lon = 73.975, currentLat = 15.0469, currentLon = 73.975, currentAccuracyM = 20.0,
                    destinationId = Ids.D1, stickerId = StickerDto.entries.first { it.wire == "coffee" }, photoUploadId = Ids.MEDIA_LA,
                ),
            )
        }
        rec("voteLocalAwareness") { la.voteLocalAwareness(Ids.REPORT, VoteRequestDto(1)) }
        rec("unvoteLocalAwareness") { la.unvoteLocalAwareness(Ids.REPORT) }
        rec("flagLocalAwareness") { la.flagLocalAwareness(Ids.REPORT, FlagRequestDto(FlagReasonDto.SPAM)) }
        rec("deleteLocalAwarenessReport") { la.deleteLocalAwarenessReport(Ids.REPORT) }
        rec("getGeofenceCell") { geo.getGeofenceCell("AUDIT_CELL") }
        rec("submitPresenceEvent") {
            crowd.submitPresenceEvent(
                PresenceEventInDto(Ids.D4, Ids.EVENT, "AUDIT_BOUNDARY_V", PresenceEventTypeDto.CONFIRMED_PRESENCE, window, PresenceAccuracyBandDto.HIGH),
            )
        }
        rec("getCommunityPresence") { crowd.getCommunityPresence(Ids.D4) }
        rec("getCrowdConditions") { crowd.getCrowdConditions(destinationIds = listOf(Ids.D1, Ids.D2), fetch = "cache") }
        rec("getCrowdConditions", "single destination on demand") { crowd.getCrowdConditions(destinationIds = listOf(Ids.D1), fetch = "demand") }
        rec("getTypicalWeek") { crowd.getTypicalWeek(Ids.D4, fetch = "cache") }
        rec("getCrowdHeatmap") { crowd.getCrowdHeatmap("73.9,15,74.1,15.1") }
        rec("getCrowdPredictions") { crowd.getCrowdPredictions(Ids.D1, day = "tomorrow") }
        rec("getQuietNearby") { crowd.getQuietNearby(destinationId = Ids.D1, limit = 10, fetch = "cache") }
        rec("getQuietNearby", "point") { crowd.getQuietNearby(lat = lat, lon = lon, radiusM = 15000) }
        rec("listCrowdAlerts") { crowd.listCrowdAlerts() }
        rec("createCrowdAlert") { crowd.createCrowdAlert(AlertCreateDto(Ids.D1, AlertTriggerDto.HIGH)) }
        rec("deleteCrowdAlert") { crowd.deleteCrowdAlert(Ids.ALERT) }
        rec("listMapRegions") { maps.listMapRegions(q = "goa", limit = 20) }
        rec("getMapRegion") { maps.getMapRegion(Ids.REGION) }
        rec("getMapRegionManifest") { maps.getMapRegionManifest(Ids.REGION) }
        rec("getTerrainManifest") { maps.getTerrainManifest(Ids.REGION) }
        rec("downloadMapFile") { maps.downloadMapFile("AUDIT_TOKEN", range = "bytes=0-9") }
        rec("getWishlist") { wish.getWishlist(limit = 100) }
        rec("getWishlist", "since sync") { wish.getWishlist(since = "2020-01-01T00:00:00Z") }
        rec("saveToWishlist") { wish.saveToWishlist(Ids.D2) }
        rec("removeFromWishlist") { wish.removeFromWishlist(Ids.D2) }
        rec("createFootprint") {
            fp.createFootprint(
                FootprintCreateDto(
                    destinationId = Ids.D1, currentLat = 15.0469, currentLon = 73.975, accuracyM = 12.5,
                    observedAt = now.toString(), experienceTags = listOf(ExperienceTagDto.PEACEFUL), review = "TEST review",
                    shareWithCommunity = true, stickerId = StickerDto.entries.first { it.wire == "beach" }, photoUploadId = Ids.MEDIA,
                ),
            )
        }
        rec("listMyFootprints") { fp.listMyFootprints(limit = 50) }
        rec("updateFootprint") { fp.updateFootprint(Ids.FOOTPRINT, FootprintUpdateDto(review = PatchField.of(null))) }
        rec("getCommunityFootprints") { fp.getCommunityFootprints(lat = lat, lon = lon, sort = CommunitySortDto.RECENT, limit = 20) }
        rec("getCommunityFootprintSummary") { fp.getCommunityFootprintSummary(Ids.D1) }
        rec("addFootprintReaction") { fp.addFootprintReaction(Ids.FOOTPRINT, ReactionKindDto.SAME_EXPERIENCE) }
        rec("removeFootprintReaction") { fp.removeFootprintReaction(Ids.FOOTPRINT, ReactionKindDto.SAME_EXPERIENCE) }
        rec("flagFootprint") { fp.flagFootprint(Ids.FOOTPRINT, FootprintFlagRequestDto(FootprintFlagReasonDto.SPAM)) }
        rec("deleteFootprint") { fp.deleteFootprint(Ids.OTHER_FOOTPRINT) }
        rec("listNotifications") { notif.listNotifications(unreadOnly = false, limit = 50) }
        rec("markNotificationRead") { notif.markNotificationRead(Ids.NOTIFICATION) }
        rec("markAllNotificationsRead") { notif.markAllNotificationsRead() }
        rec("getNotificationPreferences") { notif.getNotificationPreferences() }
        rec("updateNotificationPreferences") {
            notif.updateNotificationPreferences(
                NotificationPrefsUpdateDto(crowdAlerts = PatchField.of(true), quietHoursStart = PatchField.of("22:00"), timezone = PatchField.of("Asia/Kolkata")),
            )
        }
        rec("registerPushToken") { notif.registerPushToken(PushTokenInDto("t".repeat(40))) }
        rec("unregisterPushToken") { notif.unregisterPushToken(PushTokenInDto("t".repeat(40))) }
        rec("getSupportContact") { support.getSupportContact() }
        rec("createSupportRequest") {
            support.createSupportRequest(SupportCreateDto(SupportCategoryDto.ACCOUNT, "TEST subject", "TEST message body", appVersion = "0.1.0"))
        }
        rec("listPlans") { billing.listPlans(MarketDto.IN) }
        rec("getEntitlements") { billing.getEntitlements() }
        rec("getEntitlementKeys") { billing.getEntitlementKeys() }
        rec("verifyPurchase") {
            billing.verifyPurchase(VerifyPurchaseRequestDto(PaymentProviderDto.GOOGLE_PLAY, PlanKindDto.SUBSCRIPTION, "rova_plus_monthly", "AUDIT_PURCHASE_TOKEN"))
        }
        rec("getRewardCatalogue") { creator.getRewardCatalogue() }
        rec("redeemReward") {
            creator.redeemReward(
                java.util.UUID.randomUUID().toString(),
                com.rova.core.network.dto.RewardOrderDto(com.rova.core.network.dto.RewardCodeDto.PLUS, 1000, "AUDIT_CONDITIONS"),
            )
        }
        rec("getCreatorMe") { creator.getCreatorMe() }
        rec("submitCreatorApplication") {
            creator.submitCreatorApplication(
                ApplicationCreateDto("Other Person", "applicant@example.invalid", instagramHandle = "@other", audienceRange = AudienceRangeDto.entries.first { it.wire == "under_1k" }, acceptedTermsVersion = "v1"),
            )
        }
        rec("listMyCreatorApplications") { creator.listMyCreatorApplications() }
        rec("withdrawCreatorApplication") { creator.withdrawCreatorApplication(Ids.APPLICATION) }
        // Investigation C: the request the 63bcb0e app builds through the production mapper
        // (CreatorApplicationDraft.toDto, changed by 5f7bb2b): both handles, then a blank X handle, then both blank.
        rec("submitCreatorApplication", "C: production mapper, both handles") {
            creator.submitCreatorApplication(
                CreatorApplicationDraft("Other Person", "applicant@example.invalid", "@trail.goa", "@trail_goa", AudienceRange.UNDER_1K, "v1").toDto(),
            )
        }
        rec("submitCreatorApplication", "C: production mapper, blank X handle") {
            creator.submitCreatorApplication(
                CreatorApplicationDraft("Other Person", "applicant@example.invalid", "@trail.goa", "", AudienceRange.UNDER_1K, "v1").toDto(),
            )
        }
        rec("submitCreatorApplication", "C: production mapper, both handles blank") {
            creator.submitCreatorApplication(
                CreatorApplicationDraft("Other Person", "applicant@example.invalid", " ", "", AudienceRange.UNDER_1K, "v1").toDto(),
            )
        }
        rec("applyReferralCode") { creator.applyReferralCode(ReferralApplyDto("AUDIT_REFERRAL_CODE")) }
        rec("getMyReferrals") { creator.getMyReferrals(limit = 50) }
        rec("getRewards") { creator.getRewards(limit = 50) }
        rec("logout") { session.logout() }
        rec("deleteAccount") { profile.deleteAccount(DeleteAccountRequestDto("DELETE")) }

        val out = JsonArray(
            recorded.mapIndexed { i, r ->
                val (op, note) = labels[i]
                val bytes = r.body?.toByteArray() ?: ByteArray(0)
                val ct = r.headers["Content-Type"].orEmpty()
                buildJsonObject {
                    put("operation", op)
                    put("note", note)
                    put("method", r.method)
                    put("path", r.url.encodedPath)
                    put("query", r.url.encodedQuery ?: "")
                    put("contentType", ct)
                    put("hasAuthorization", r.headers["Authorization"] != null)
                    put("idempotencyKey", r.headers["Idempotency-Key"] != null)
                    put("headerNames", JsonArray(r.headers.names().sorted().map(::JsonPrimitive)))
                    if (ct.startsWith("application/json")) put("bodyText", bytes.decodeToString())
                    else if (bytes.isNotEmpty()) put("bodyBase64", Base64.getEncoder().encodeToString(bytes))
                }
            },
        )
        AuditSupport.write("android_requests.json", out)
        assertEquals(labels.size, recorded.size)
    }
}
