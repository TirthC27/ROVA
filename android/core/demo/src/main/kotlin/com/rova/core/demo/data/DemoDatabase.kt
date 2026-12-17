package com.rova.core.demo.data

import android.content.Context
import androidx.room.Database
import androidx.room.Room
import androidx.room.RoomDatabase

/**
 * The separate, seeded demo backend database (ADR-A013, ADR-A402). It exists only in the
 * demoDebug app sandbox. The schema has no migrations: the content is reproducible from the
 * versioned seed, so a schema change simply recreates it.
 */
@Database(
    entities = [
        MetaRow::class,
        UserRow::class,
        PreferencesRow::class,
        ConsentRow::class,
        SessionRow::class,
        AccessTokenRow::class,
        RefreshTokenRow::class,
        PlaceRow::class,
        DestinationRow::class,
        PhotoRow::class,
        WishlistRow::class,
        FootprintRow::class,
        FootprintReactionRow::class,
        LocalAwarenessRow::class,
        LaVoteRow::class,
        LaFlagRow::class,
        NotificationRow::class,
        NotificationPrefsRow::class,
        PushTokenRow::class,
        CrowdAlertRow::class,
        CrowdObservationRow::class,
        PlanRow::class,
        StorePurchaseRow::class,
        PurchaseRow::class,
        EntitlementRow::class,
        CreatorApplicationRow::class,
        CreatorRow::class,
        ReferralRow::class,
        LedgerRow::class,
        IdempotencyRow::class,
        SupportRequestRow::class,
    ],
    version = 1,
    exportSchema = true,
)
abstract class DemoDatabase : RoomDatabase() {
    abstract fun dao(): DemoDao

    companion object {
        const val NAME = "rova-demo-backend.db"

        fun create(context: Context): DemoDatabase =
            Room.databaseBuilder(context.applicationContext, DemoDatabase::class.java, NAME)
                .fallbackToDestructiveMigration(dropAllTables = true)
                .build()

        /** Tests only. */
        fun inMemory(context: Context): DemoDatabase =
            Room.inMemoryDatabaseBuilder(context.applicationContext, DemoDatabase::class.java)
                .allowMainThreadQueries()
                .build()
    }
}
