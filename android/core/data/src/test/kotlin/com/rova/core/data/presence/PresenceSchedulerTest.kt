package com.rova.core.data.presence

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import androidx.work.WorkInfo
import androidx.work.WorkManager
import androidx.work.testing.WorkManagerTestInitHelper
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner

@RunWith(RobolectricTestRunner::class)
class PresenceSchedulerTest {
    private val context: Context = ApplicationProvider.getApplicationContext()

    private fun pending(job: PresenceJob) = WorkManager.getInstance(context).getWorkInfosForUniqueWork(job.workName).get()
        .count { it.state == WorkInfo.State.ENQUEUED || it.state == WorkInfo.State.BLOCKED }

    @Test
    fun cancellingTheRecheckByNameLeavesOtherWorkAndCancelAllRemovesEverything() {
        WorkManagerTestInitHelper.initializeTestWorkManager(context)
        val scheduler = WorkManagerPresenceScheduler(context)
        val jobs = listOf(PresenceJob.RECHECK, PresenceJob.DWELL, PresenceJob.HEARTBEAT, PresenceJob.UPLOAD, PresenceJob.REGION)
        jobs.forEach { scheduler.schedule(it, 600, JobPolicy.REPLACE) }

        scheduler.cancel(PresenceJob.RECHECK)
        assertEquals(listOf(0, 1, 1, 1, 1), jobs.map(::pending))

        scheduler.cancelAll()
        assertEquals(listOf(0, 0, 0, 0, 0), jobs.map(::pending))
    }
}
