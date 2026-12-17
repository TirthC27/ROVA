package com.rova.core.demo.data

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Upsert

/**
 * Blocking DAO: the demo backend answers OkHttp requests synchronously on OkHttp's worker
 * threads, never on the main thread. Data sets are small (tens to hundreds of rows), so most
 * filtering and ordering happens in Kotlin to mirror the backend's semantics exactly.
 */
@Dao
interface DemoDao {
    // --- meta ---------------------------------------------------------------------------------
    @Query("SELECT value FROM meta WHERE `key` = :key")
    fun meta(key: String): String?

    @Upsert
    fun putMeta(row: MetaRow)

    // --- users, preferences, consents -----------------------------------------------------------
    @Insert(onConflict = OnConflictStrategy.ABORT)
    fun insertUser(row: UserRow)

    @Upsert
    fun upsertUser(row: UserRow)

    @Query("SELECT * FROM users WHERE id = :id")
    fun user(id: String): UserRow?

    @Query("SELECT * FROM users WHERE accountKey = :accountKey")
    fun userByAccountKey(accountKey: String): UserRow?

    @Query("SELECT * FROM users ORDER BY id")
    fun allUsers(): List<UserRow>

    @Query("DELETE FROM users WHERE id = :id")
    fun deleteUser(id: String)

    @Query("SELECT * FROM preferences WHERE userId = :userId")
    fun preferences(userId: String): PreferencesRow?

    @Upsert
    fun upsertPreferences(row: PreferencesRow)

    @Query("SELECT * FROM consents WHERE userId = :userId")
    fun consents(userId: String): List<ConsentRow>

    @Upsert
    fun upsertConsent(row: ConsentRow)

    // --- sessions -------------------------------------------------------------------------------
    @Insert
    fun insertSession(row: SessionRow)

    @Upsert
    fun upsertSession(row: SessionRow)

    @Query("SELECT * FROM sessions WHERE id = :id")
    fun session(id: String): SessionRow?

    @Query("SELECT * FROM sessions WHERE userId = :userId")
    fun sessionsForUser(userId: String): List<SessionRow>

    @Insert
    fun insertAccessToken(row: AccessTokenRow)

    @Query("SELECT * FROM access_tokens WHERE tokenHash = :hash")
    fun accessToken(hash: String): AccessTokenRow?

    @Insert
    fun insertRefreshToken(row: RefreshTokenRow)

    @Upsert
    fun upsertRefreshToken(row: RefreshTokenRow)

    @Query("SELECT * FROM refresh_tokens WHERE tokenHash = :hash")
    fun refreshToken(hash: String): RefreshTokenRow?

    // --- catalogue (immutable after seeding) ----------------------------------------------------
    @Insert
    fun insertPlaces(rows: List<PlaceRow>)

    @Query("SELECT * FROM places ORDER BY id")
    fun allPlaces(): List<PlaceRow>

    @Insert
    fun insertDestinations(rows: List<DestinationRow>)

    @Query("SELECT * FROM destinations ORDER BY id")
    fun allDestinations(): List<DestinationRow>

    @Insert
    fun insertPhotos(rows: List<PhotoRow>)

    @Query("SELECT * FROM photos ORDER BY destinationId, position, id")
    fun allPhotos(): List<PhotoRow>

    // --- wishlist -------------------------------------------------------------------------------
    @Upsert
    fun upsertWishlist(row: WishlistRow)

    @Query("SELECT * FROM wishlist WHERE userId = :userId AND destinationId = :destinationId")
    fun wishlistItem(userId: String, destinationId: String): WishlistRow?

    @Query("SELECT * FROM wishlist WHERE userId = :userId")
    fun wishlistForUser(userId: String): List<WishlistRow>

    @Query("SELECT * FROM wishlist WHERE deletedAt IS NULL")
    fun allActiveWishlist(): List<WishlistRow>

    // --- footprints -----------------------------------------------------------------------------
    @Upsert
    fun upsertFootprint(row: FootprintRow)

    @Query("SELECT * FROM footprints WHERE id = :id")
    fun footprint(id: String): FootprintRow?

    @Query("SELECT * FROM footprints WHERE userId = :userId")
    fun footprintsForUser(userId: String): List<FootprintRow>

    @Query("SELECT * FROM footprints WHERE visibility = 'community' AND moderationStatus = 'visible'")
    fun communityFootprints(): List<FootprintRow>

    @Query("DELETE FROM footprints WHERE id = :id")
    fun deleteFootprint(id: String)

    @Insert(onConflict = OnConflictStrategy.IGNORE)
    fun insertReaction(row: FootprintReactionRow): Long

    @Query("DELETE FROM footprint_reactions WHERE footprintId = :footprintId AND userId = :userId AND kind = :kind")
    fun deleteReaction(footprintId: String, userId: String, kind: String)

    @Query("SELECT * FROM footprint_reactions WHERE footprintId = :footprintId")
    fun reactionsFor(footprintId: String): List<FootprintReactionRow>

    @Query("SELECT * FROM footprint_reactions WHERE userId = :userId")
    fun reactionsByUser(userId: String): List<FootprintReactionRow>

    @Query("DELETE FROM footprint_reactions WHERE footprintId = :footprintId")
    fun deleteReactionsFor(footprintId: String)

    // --- Local Awareness ------------------------------------------------------------------------
    @Upsert
    fun upsertReport(row: LocalAwarenessRow)

    @Query("SELECT * FROM la_reports WHERE id = :id")
    fun report(id: String): LocalAwarenessRow?

    @Query("SELECT * FROM la_reports")
    fun allReports(): List<LocalAwarenessRow>

    @Query("DELETE FROM la_reports WHERE id = :id")
    fun deleteReport(id: String)

    @Upsert
    fun upsertVote(row: LaVoteRow)

    @Query("DELETE FROM la_votes WHERE reportId = :reportId AND userId = :userId")
    fun deleteVote(reportId: String, userId: String)

    @Query("SELECT * FROM la_votes WHERE reportId = :reportId")
    fun votesFor(reportId: String): List<LaVoteRow>

    @Query("SELECT * FROM la_votes WHERE userId = :userId")
    fun votesByUser(userId: String): List<LaVoteRow>

    @Insert(onConflict = OnConflictStrategy.IGNORE)
    fun insertFlag(row: LaFlagRow): Long

    // --- notifications --------------------------------------------------------------------------
    @Upsert
    fun upsertNotification(row: NotificationRow)

    @Query("SELECT * FROM notifications WHERE userId = :userId")
    fun notificationsForUser(userId: String): List<NotificationRow>

    @Query("SELECT * FROM notifications WHERE id = :id")
    fun notification(id: String): NotificationRow?

    @Query("UPDATE notifications SET readAt = :readAt WHERE userId = :userId AND readAt IS NULL")
    fun markAllRead(userId: String, readAt: Long)

    @Query("SELECT * FROM notification_prefs WHERE userId = :userId")
    fun notificationPrefs(userId: String): NotificationPrefsRow?

    @Upsert
    fun upsertNotificationPrefs(row: NotificationPrefsRow)

    @Upsert
    fun upsertPushToken(row: PushTokenRow)

    @Query("SELECT * FROM push_tokens WHERE token = :token")
    fun pushToken(token: String): PushTokenRow?

    @Query("SELECT * FROM push_tokens WHERE sessionId = :sessionId")
    fun pushTokensForSession(sessionId: String): List<PushTokenRow>

    // --- crowds ---------------------------------------------------------------------------------
    @Upsert
    fun upsertAlert(row: CrowdAlertRow)

    @Query("SELECT * FROM crowd_alerts WHERE userId = :userId")
    fun alertsForUser(userId: String): List<CrowdAlertRow>

    @Query("SELECT * FROM crowd_alerts WHERE id = :id")
    fun alert(id: String): CrowdAlertRow?

    @Query("DELETE FROM crowd_alerts WHERE id = :id")
    fun deleteAlert(id: String)

    @Query("DELETE FROM crowd_alerts WHERE userId = :userId")
    fun deleteAlertsForUser(userId: String)

    @Insert(onConflict = OnConflictStrategy.IGNORE)
    fun insertObservation(row: CrowdObservationRow): Long

    // --- billing --------------------------------------------------------------------------------
    @Insert
    fun insertPlans(rows: List<PlanRow>)

    @Query("SELECT * FROM plans ORDER BY sortOrder, code")
    fun allPlans(): List<PlanRow>

    @Upsert
    fun upsertStorePurchase(row: StorePurchaseRow)

    @Query("SELECT * FROM store_purchases WHERE purchaseToken = :token")
    fun storePurchase(token: String): StorePurchaseRow?

    @Query("SELECT * FROM store_purchases ORDER BY purchaseTimeMillis")
    fun allStorePurchases(): List<StorePurchaseRow>

    @Upsert
    fun upsertPurchase(row: PurchaseRow)

    @Query("SELECT * FROM purchases WHERE purchaseToken = :token")
    fun purchaseByToken(token: String): PurchaseRow?

    @Query("SELECT * FROM purchases WHERE id = :id")
    fun purchase(id: String): PurchaseRow?

    @Query("SELECT * FROM purchases WHERE userId = :userId")
    fun purchasesForUser(userId: String): List<PurchaseRow>

    @Upsert
    fun upsertEntitlement(row: EntitlementRow)

    @Query("SELECT * FROM entitlements WHERE userId = :userId")
    fun entitlementsForUser(userId: String): List<EntitlementRow>

    @Query("SELECT * FROM entitlements WHERE purchaseId = :purchaseId")
    fun entitlementForPurchase(purchaseId: String): EntitlementRow?

    @Query("SELECT * FROM entitlements WHERE source = 'subscription' AND isPaid = 1")
    fun paidSubscriptionEntitlements(): List<EntitlementRow>

    // --- creators -------------------------------------------------------------------------------
    @Upsert
    fun upsertApplication(row: CreatorApplicationRow)

    @Query("SELECT * FROM creator_applications WHERE userId = :userId")
    fun applicationsForUser(userId: String): List<CreatorApplicationRow>

    @Query("SELECT * FROM creator_applications WHERE id = :id")
    fun application(id: String): CreatorApplicationRow?

    @Upsert
    fun upsertCreator(row: CreatorRow)

    @Query("SELECT * FROM creators WHERE userId = :userId")
    fun creatorForUser(userId: String): CreatorRow?

    @Query("SELECT * FROM creators WHERE id = :id")
    fun creator(id: String): CreatorRow?

    @Query("SELECT * FROM creators WHERE referralCode = :code")
    fun creatorByCode(code: String): CreatorRow?

    @Query("SELECT COUNT(*) FROM creators WHERE status = 'active'")
    fun activeCreatorCount(): Int

    @Upsert
    fun upsertReferral(row: ReferralRow)

    @Insert(onConflict = OnConflictStrategy.ABORT)
    fun insertReferral(row: ReferralRow)

    @Query("SELECT * FROM referrals WHERE creatorId = :creatorId")
    fun referralsForCreator(creatorId: String): List<ReferralRow>

    @Query("SELECT * FROM referrals WHERE referredUserId = :userId")
    fun referralForReferredUser(userId: String): ReferralRow?

    @Query("SELECT * FROM referrals WHERE convertingPurchaseId = :purchaseId")
    fun referralForPurchase(purchaseId: String): ReferralRow?

    @Insert(onConflict = OnConflictStrategy.IGNORE)
    fun insertLedger(row: LedgerRow): Long

    @Query("SELECT * FROM points_ledger WHERE userId = :userId ORDER BY id DESC")
    fun ledgerForUser(userId: String): List<LedgerRow>

    @Query("SELECT * FROM points_ledger WHERE idempotencyKey = :key")
    fun ledgerByKey(key: String): LedgerRow?

    @Query("SELECT COALESCE(SUM(delta), 0) FROM points_ledger WHERE userId = :userId")
    fun pointsBalance(userId: String): Int

    // --- idempotency, support -------------------------------------------------------------------
    @Query("SELECT * FROM idempotency_keys WHERE scope = :scope AND `key` = :key")
    fun idempotency(scope: String, key: String): IdempotencyRow?

    @Insert(onConflict = OnConflictStrategy.ABORT)
    fun insertIdempotency(row: IdempotencyRow)

    @Query("DELETE FROM idempotency_keys WHERE createdAt < :cutoff")
    fun purgeIdempotency(cutoff: Long)

    @Insert
    fun insertSupportRequest(row: SupportRequestRow)

    @Query("SELECT * FROM support_requests WHERE userId = :userId")
    fun supportRequestsForUser(userId: String): List<SupportRequestRow>

    // --- account deletion (personal data only; purchases are unlinked, as the backend does) ------
    @Query("DELETE FROM preferences WHERE userId = :userId")
    fun deletePreferences(userId: String)

    @Query("DELETE FROM consents WHERE userId = :userId")
    fun deleteConsents(userId: String)

    @Query("DELETE FROM wishlist WHERE userId = :userId")
    fun deleteWishlist(userId: String)

    @Query("DELETE FROM footprint_reactions WHERE userId = :userId")
    fun deleteReactionsByUser(userId: String)

    @Query("DELETE FROM footprints WHERE userId = :userId")
    fun deleteFootprintsForUser(userId: String)

    @Query("DELETE FROM la_votes WHERE userId = :userId")
    fun deleteVotesByUser(userId: String)

    @Query("DELETE FROM la_reports WHERE authorUserId = :userId")
    fun deleteReportsByUser(userId: String)

    @Query("DELETE FROM notifications WHERE userId = :userId")
    fun deleteNotifications(userId: String)

    @Query("DELETE FROM notification_prefs WHERE userId = :userId")
    fun deleteNotificationPrefs(userId: String)

    @Query("DELETE FROM push_tokens WHERE userId = :userId")
    fun deletePushTokens(userId: String)

    @Query("DELETE FROM entitlements WHERE userId = :userId")
    fun deleteEntitlements(userId: String)

    @Query("UPDATE purchases SET userId = NULL WHERE userId = :userId")
    fun unlinkPurchases(userId: String)

    @Query("DELETE FROM creator_applications WHERE userId = :userId")
    fun deleteApplications(userId: String)

    @Query("DELETE FROM creators WHERE userId = :userId")
    fun deleteCreator(userId: String)

    @Query("DELETE FROM referrals WHERE referredUserId = :userId")
    fun deleteReferralOf(userId: String)

    @Query("DELETE FROM support_requests WHERE userId = :userId")
    fun deleteSupportRequests(userId: String)

    /** Ledger maintenance on account deletion only (the backend enables it for this case). */
    @Query("DELETE FROM points_ledger WHERE userId = :userId")
    fun deleteLedger(userId: String)

    @Query("DELETE FROM referrals WHERE creatorId = :creatorId")
    fun deleteReferralsOfCreator(creatorId: String)

    @Query("UPDATE sessions SET revokedAt = :at, revokeReason = 'account_deleted' WHERE userId = :userId AND revokedAt IS NULL")
    fun revokeSessionsForUser(userId: String, at: Long)
}
