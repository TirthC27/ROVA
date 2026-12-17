package com.rova.core.data.di

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import androidx.work.testing.WorkManagerTestInitHelper
import com.rova.core.common.config.AppConfig
import com.rova.core.common.config.AppMode
import com.rova.core.common.config.BillingChannelKind
import com.rova.core.common.config.BuildEnvironment
import com.rova.core.common.config.PushProviderKind
import com.rova.core.data.cleanup.DataCleanup
import com.rova.core.data.repository.CreatorRepository
import com.rova.core.data.repository.CrowdContributionRepository
import com.rova.core.data.repository.CrowdRepository
import com.rova.core.data.repository.DestinationRepository
import com.rova.core.data.repository.ExploreRepository
import com.rova.core.data.repository.FootprintRepository
import com.rova.core.data.repository.HiddenGemsRepository
import com.rova.core.data.repository.LocalAwarenessRepository
import com.rova.core.data.repository.MapRegionRepository
import com.rova.core.data.repository.NotificationRepository
import com.rova.core.data.repository.PlansRepository
import com.rova.core.data.repository.ProfileRepository
import com.rova.core.data.repository.PurchaseRepository
import com.rova.core.data.repository.SearchRepository
import com.rova.core.data.repository.SupportRepository
import com.rova.core.data.repository.UserPreferencesRepository
import com.rova.core.data.repository.WishlistRepository
import com.rova.core.data.sync.DataSync
import com.rova.core.data.testing.FakeTokenSource
import com.rova.core.maps.manifest.OfflineManifestSource
import com.rova.core.network.auth.AuthTokenSource
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.android.testing.HiltAndroidRule
import dagger.hilt.android.testing.HiltAndroidTest
import dagger.hilt.android.testing.HiltTestApplication
import dagger.hilt.components.SingletonComponent
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import java.util.Optional
import javax.inject.Inject
import javax.inject.Singleton

/**
 * The `:core:data` Hilt graph with the real `:core:network`, `:core:database`, `:core:datastore`
 * and `:core:maps` modules. Only what the app module or `:core:session` will bind is supplied
 * here ([AppConfig], [AuthTokenSource]).
 */
@HiltAndroidTest
@Config(application = HiltTestApplication::class)
@RunWith(RobolectricTestRunner::class)
class DataGraphTest {
    @get:Rule
    val hilt = HiltAndroidRule(this)

    @Inject lateinit var explore: ExploreRepository
    @Inject lateinit var search: SearchRepository
    @Inject lateinit var destination: DestinationRepository
    @Inject lateinit var crowd: CrowdRepository
    @Inject lateinit var crowdContribution: CrowdContributionRepository
    @Inject lateinit var localAwareness: LocalAwarenessRepository
    @Inject lateinit var footprint: FootprintRepository
    @Inject lateinit var mapRegion: MapRegionRepository
    @Inject lateinit var wishlist: WishlistRepository
    @Inject lateinit var notification: NotificationRepository
    @Inject lateinit var profile: ProfileRepository
    @Inject lateinit var support: SupportRepository
    @Inject lateinit var plans: PlansRepository
    @Inject lateinit var purchase: PurchaseRepository
    @Inject lateinit var hiddenGems: HiddenGemsRepository
    @Inject lateinit var creator: CreatorRepository
    @Inject lateinit var userPreferences: UserPreferencesRepository
    @Inject lateinit var manifestSource: Optional<OfflineManifestSource>
    @Inject lateinit var cleanup: DataCleanup
    @Inject lateinit var sync: DataSync

    @Before
    fun setUp() {
        WorkManagerTestInitHelper.initializeTestWorkManager(ApplicationProvider.getApplicationContext<Context>())
    }

    @Test
    fun everyRepositoryAndTheManifestSourceAreBound() {
        hilt.inject()
        assertTrue(wishlist is com.rova.core.data.wishlist.OfflineFirstWishlistRepository)
        assertTrue(manifestSource.isPresent)
        assertTrue(manifestSource.get() is com.rova.core.data.maps.ApiOfflineManifestSource)
    }

    @Module
    @InstallIn(SingletonComponent::class)
    object AppBindings {
        @Provides
        @Singleton
        fun appConfig(): AppConfig = AppConfig(
            environment = BuildEnvironment.DEBUG,
            apiBaseUrl = null,
            googleWebClientId = null,
            mapStyleUrl = null,
            terrainSourceUrl = null,
            billingChannel = BillingChannelKind.NONE,
            pushProvider = PushProviderKind.NONE,
            supportEmail = null,
            agencyContactEmail = null,
            versionName = "0.1.0-test",
            mode = AppMode.LIVE,
        )

        @Provides
        @Singleton
        fun tokenSource(): AuthTokenSource = FakeTokenSource(null)
    }
}
