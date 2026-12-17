package com.rova.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.core.splashscreen.SplashScreen.Companion.installSplashScreen
import com.rova.app.ui.RovaAppShell
import com.rova.core.common.config.AppConfig
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.navigation.FeatureEntry
import dagger.hilt.android.AndroidEntryPoint
import javax.inject.Inject

@AndroidEntryPoint
class MainActivity : ComponentActivity() {

    @Inject
    lateinit var featureEntries: Set<@JvmSuppressWildcards FeatureEntry>

    @Inject
    lateinit var appConfig: AppConfig

    override fun onCreate(savedInstanceState: Bundle?) {
        installSplashScreen()
        enableEdgeToEdge()
        super.onCreate(savedInstanceState)
        setContent {
            // Task 12 (Lane A) replaces the fixed theme with persisted Beach/Mountain +
            // appearance preferences and adds the start gate.
            RovaTheme {
                RovaAppShell(featureEntries = featureEntries, isDemo = appConfig.isDemo)
            }
        }
    }
}
