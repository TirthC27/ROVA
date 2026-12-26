package com.rova.app

import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.compose.runtime.getValue
import androidx.core.splashscreen.SplashScreen.Companion.installSplashScreen
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.rova.app.ui.AppShellViewModel
import com.rova.app.ui.RovaAppShell
import com.rova.core.data.presence.VenuePresence
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.navigation.FeatureEntry
import dagger.hilt.android.AndroidEntryPoint
import javax.inject.Inject

@AndroidEntryPoint
class MainActivity : ComponentActivity() {

    @Inject
    lateinit var featureEntries: Set<@JvmSuppressWildcards FeatureEntry>

    @Inject
    lateinit var venuePresence: VenuePresence

    private val shellViewModel: AppShellViewModel by viewModels()

    override fun onResume() {
        super.onResume()
        venuePresence.onAppForeground()
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        val splash = installSplashScreen()
        enableEdgeToEdge()
        super.onCreate(savedInstanceState)
        // Keep the system splash until the start gate has decided (Task 12).
        splash.setKeepOnScreenCondition { shellViewModel.startRoute.value == null }
        if (savedInstanceState == null) shellViewModel.onDeepLink(intent?.dataString)
        if (savedInstanceState == null) venuePresence.onAppStart()
        setContent {
            val look by shellViewModel.appearance.collectAsStateWithLifecycle()
            RovaTheme(visualTheme = look.visualTheme, appearance = look.appearance) {
                androidx.compose.runtime.CompositionLocalProvider(
                    com.rova.core.designsystem.LocalPrivatePreview provides (BuildConfig.APP_MODE == "DEMO"),
                ) {
                    RovaAppShell(featureEntries = featureEntries, viewModel = shellViewModel)
                }
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        shellViewModel.onDeepLink(intent.dataString)
    }
}
