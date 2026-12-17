package com.rova.core.datastore

import androidx.datastore.preferences.core.edit
import app.cash.turbine.test
import com.rova.core.model.Appearance
import com.rova.core.model.Area
import com.rova.core.model.Coordinates
import com.rova.core.model.GeoBounds
import com.rova.core.model.OnboardingProgress
import com.rova.core.model.VisualTheme
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File

class RovaPreferencesDataSourceTest {
    @get:Rule
    val tmp = TemporaryFolder()

    private val file: File get() = File(tmp.root, "rova_preferences.preferences_pb")

    private fun TestScope.newDataSource(scope: CoroutineScope = backgroundScope) =
        RovaPreferencesDataSource(hostPreferencesDataStore(scope, file))

    private val goa = Area(
        id = "area-south-goa",
        name = "South Goa",
        parentName = "Goa",
        center = Coordinates(15.17, 74.05),
        bounds = GeoBounds(south = 14.9, west = 73.9, north = 15.4, east = 74.3),
    )

    @Test
    fun emptyStoreYieldsDefaults() = runTest {
        val prefs = newDataSource().data.first()
        assertEquals(LocalPreferences.Defaults, prefs)
        assertEquals(VisualTheme.BEACH, prefs.visualTheme)
        assertEquals(Appearance.SYSTEM, prefs.appearance)
        assertFalse(prefs.crowdContributionConsent)
        assertEquals(OnboardingProgress.Initial, prefs.onboarding)
        assertNull(prefs.lastManualArea)
    }

    @Test
    fun valuesRoundTrip() = runTest {
        val source = newDataSource()
        source.setVisualTheme(VisualTheme.MOUNTAIN)
        source.setAppearance(Appearance.DARK)
        source.setCrowdContributionConsent(true)
        source.setIntroCompleted(true)
        source.setNameConfirmed(true)
        source.setThemeChosen(true)
        source.setPermissionsExplained(true)
        source.setLastManualArea(goa)

        val prefs = source.data.first()
        assertEquals(VisualTheme.MOUNTAIN, prefs.visualTheme)
        assertEquals(Appearance.DARK, prefs.appearance)
        assertTrue(prefs.crowdContributionConsent)
        assertEquals(OnboardingProgress(true, true, true, true), prefs.onboarding)
        assertTrue(prefs.onboarding.setupCompleted)
        assertEquals(goa, prefs.lastManualArea)
    }

    @Test
    fun valuesPersistAcrossInstances() = runTest {
        val firstScope = CoroutineScope(coroutineContext + Job())
        val first = newDataSource(firstScope)
        first.setVisualTheme(VisualTheme.MOUNTAIN)
        first.setLastManualArea(goa)
        firstScope.coroutineContext[Job]!!.cancelAndJoin()

        val reopened = newDataSource().data.first()
        assertEquals(VisualTheme.MOUNTAIN, reopened.visualTheme)
        assertEquals(goa, reopened.lastManualArea)
    }

    @Test
    fun areaWithoutCentreOrBoundsRoundTrips() = runTest {
        val source = newDataSource()
        val area = Area(id = "area-1", name = "Tirthan Valley", parentName = null, center = null, bounds = null)
        source.setLastManualArea(goa)
        source.setLastManualArea(area)
        // Replacing an area must not leave the previous area's centre or bounds behind.
        assertEquals(area, source.data.first().lastManualArea)
    }

    @Test
    fun clearingAreaRemovesIt() = runTest {
        val source = newDataSource()
        source.setLastManualArea(goa)
        source.setLastManualArea(null)
        assertNull(source.data.first().lastManualArea)
    }

    @Test
    fun clearResetsEverythingToDefaults() = runTest {
        val source = newDataSource()
        source.setVisualTheme(VisualTheme.MOUNTAIN)
        source.setAppearance(Appearance.LIGHT)
        source.setCrowdContributionConsent(true)
        source.setIntroCompleted(true)
        source.setLastManualArea(goa)

        source.clear()

        assertEquals(LocalPreferences.Defaults, source.data.first())
    }

    @Test
    fun unknownStoredEnumValuesFallBackToDefaults() = runTest {
        val dataStore = hostPreferencesDataStore(backgroundScope, file)
        dataStore.edit {
            it[RovaPreferencesDataSource.Keys.VisualTheme] = "FOREST"
            it[RovaPreferencesDataSource.Keys.Appearance] = "SEPIA"
        }
        val prefs = RovaPreferencesDataSource(dataStore).data.first()
        assertEquals(VisualTheme.BEACH, prefs.visualTheme)
        assertEquals(Appearance.SYSTEM, prefs.appearance)
    }

    @Test
    fun outOfRangeCentreIsDroppedInsteadOfCrashing() = runTest {
        val dataStore = hostPreferencesDataStore(backgroundScope, file)
        dataStore.edit {
            it[RovaPreferencesDataSource.Keys.ManualAreaId] = "area-1"
            it[RovaPreferencesDataSource.Keys.ManualAreaName] = "Somewhere"
            it[RovaPreferencesDataSource.Keys.ManualAreaCenterLatitude] = 123.0
            it[RovaPreferencesDataSource.Keys.ManualAreaCenterLongitude] = 10.0
        }
        val area = RovaPreferencesDataSource(dataStore).data.first().lastManualArea
        assertEquals("area-1", area?.id)
        assertNull(area?.center)
    }

    @Test
    fun corruptedFileFallsBackToDefaultsAndRecovers() = runTest {
        // A varint that never terminates: not a parseable preferences protobuf.
        file.writeBytes(ByteArray(32) { 0xFF.toByte() })

        val source = newDataSource()
        assertEquals(LocalPreferences.Defaults, source.data.first())

        source.setVisualTheme(VisualTheme.MOUNTAIN)
        assertEquals(VisualTheme.MOUNTAIN, source.data.first().visualTheme)
    }

    @Test
    fun flowEmitsOnChangeOnly() = runTest {
        val source = newDataSource()
        source.data.test {
            assertEquals(VisualTheme.BEACH, awaitItem().visualTheme)
            source.setVisualTheme(VisualTheme.MOUNTAIN)
            assertEquals(VisualTheme.MOUNTAIN, awaitItem().visualTheme)
            // Writing the same value does not produce a duplicate emission.
            source.setVisualTheme(VisualTheme.MOUNTAIN)
            source.setAppearance(Appearance.DARK)
            assertEquals(Appearance.DARK, awaitItem().appearance)
            cancelAndIgnoreRemainingEvents()
        }
    }
}
