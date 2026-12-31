package com.rova.app.di

import com.rova.core.common.config.AppMode
import com.rova.core.common.config.BuildEnvironment
import org.junit.Assert.assertThrows
import org.junit.Test

/** ADR-A013 mode/environment rule: DEMO needs DEBUG or PERF; PERF needs DEMO. */
class AppConfigModuleTest {

    @Test fun demoIsAllowedInDebugAndPerf() {
        AppConfigModule.checkModeAndEnvironment(AppMode.DEMO, BuildEnvironment.DEBUG)
        AppConfigModule.checkModeAndEnvironment(AppMode.DEMO, BuildEnvironment.PERF)
    }

    @Test fun demoIsRejectedInStagingAndRelease() {
        assertThrows(IllegalStateException::class.java) {
            AppConfigModule.checkModeAndEnvironment(AppMode.DEMO, BuildEnvironment.STAGING)
        }
        assertThrows(IllegalStateException::class.java) {
            AppConfigModule.checkModeAndEnvironment(AppMode.DEMO, BuildEnvironment.RELEASE)
        }
    }

    @Test fun liveIsAllowedInDebugStagingAndRelease() {
        AppConfigModule.checkModeAndEnvironment(AppMode.LIVE, BuildEnvironment.DEBUG)
        AppConfigModule.checkModeAndEnvironment(AppMode.LIVE, BuildEnvironment.STAGING)
        AppConfigModule.checkModeAndEnvironment(AppMode.LIVE, BuildEnvironment.RELEASE)
    }

    @Test fun perfIsRejectedInLiveMode() {
        assertThrows(IllegalStateException::class.java) {
            AppConfigModule.checkModeAndEnvironment(AppMode.LIVE, BuildEnvironment.PERF)
        }
    }
}
