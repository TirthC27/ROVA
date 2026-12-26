package com.rova.core.network.dto

import kotlinx.serialization.Serializable

/*
 * Contract enums (inline `enum` lists in contracts/openapi.yaml 0.7.0). One Kotlin enum per
 * distinct value set; the conformance test checks that each DTO enum has exactly the contract's
 * values. See WireEnum for the UNKNOWN handling.
 */

@Serializable(with = CrowdStatusDto.Serializer::class)
enum class CrowdStatusDto(override val wire: String) : WireEnum {
    OBSERVED("observed"), ESTIMATED("estimated"), PREDICTED("predicted"), UNAVAILABLE("unavailable"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<CrowdStatusDto>("CrowdStatus", CrowdStatusDto.entries, CrowdStatusDto.UNKNOWN)
}

/** `low | moderate | high` (crowd level, best time, prediction window, heat cell). */
@Serializable(with = CrowdLevelDto.Serializer::class)
enum class CrowdLevelDto(override val wire: String) : WireEnum {
    LOW("low"), MODERATE("moderate"), HIGH("high"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<CrowdLevelDto>("CrowdLevel", CrowdLevelDto.entries, CrowdLevelDto.UNKNOWN)
}

/** `low | medium | high` */
@Serializable(with = ConfidenceDto.Serializer::class)
enum class ConfidenceDto(override val wire: String) : WireEnum {
    LOW("low"), MEDIUM("medium"), HIGH("high"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<ConfidenceDto>("Confidence", ConfidenceDto.entries, ConfidenceDto.UNKNOWN)
}

@Serializable(with = CrowdSourceDto.Serializer::class)
enum class CrowdSourceDto(override val wire: String) : WireEnum {
    ROVA("rova"), BESTTIME("besttime"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<CrowdSourceDto>("CrowdSource", CrowdSourceDto.entries, CrowdSourceDto.UNKNOWN)
}

/** `TypicalWeekResponse.status` */
@Serializable(with = TypicalWeekStatusDto.Serializer::class)
enum class TypicalWeekStatusDto(override val wire: String) : WireEnum {
    AVAILABLE("available"), UNAVAILABLE("unavailable"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<TypicalWeekStatusDto>("TypicalWeekStatus", TypicalWeekStatusDto.entries, TypicalWeekStatusDto.UNKNOWN)
}

@Serializable(with = CrowdBasisDto.Serializer::class)
enum class CrowdBasisDto(override val wire: String) : WireEnum {
    AUTHORIZED_SOURCE("authorized_source"), ROVA_CONTRIBUTOR_SAMPLE("rova_contributor_sample"),
    HISTORICAL_MODEL("historical_model"), SIMULATED("simulated"), PROVIDER_LIVE("provider_live"),
    UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<CrowdBasisDto>("CrowdBasis", CrowdBasisDto.entries, CrowdBasisDto.UNKNOWN)
}

/** `HeatCell.status`: `observed | estimated` */
@Serializable(with = HeatCellStatusDto.Serializer::class)
enum class HeatCellStatusDto(override val wire: String) : WireEnum {
    OBSERVED("observed"), ESTIMATED("estimated"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<HeatCellStatusDto>("HeatCellStatus", HeatCellStatusDto.entries, HeatCellStatusDto.UNKNOWN)
}

/** `AlertCreate.trigger_level`: `low` = tell me when it is quiet, `high` = warn me when it is busy. */
@Serializable(with = AlertTriggerDto.Serializer::class)
enum class AlertTriggerDto(override val wire: String) : WireEnum {
    LOW("low"), HIGH("high"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<AlertTriggerDto>("AlertTrigger", AlertTriggerDto.entries, AlertTriggerDto.UNKNOWN)
}

@Serializable(with = PredictionStatusDto.Serializer::class)
enum class PredictionStatusDto(override val wire: String) : WireEnum {
    PREDICTED("predicted"), UNAVAILABLE("unavailable"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<PredictionStatusDto>("PredictionStatus", PredictionStatusDto.entries, PredictionStatusDto.UNKNOWN)
}

@Serializable(with = QuietVerificationDto.Serializer::class)
enum class QuietVerificationDto(override val wire: String) : WireEnum {
    VERIFIED_QUIETER("verified_quieter"), VERIFIED_LOW("verified_low"), UNVERIFIED("unverified"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<QuietVerificationDto>("QuietVerification", QuietVerificationDto.entries, QuietVerificationDto.UNKNOWN)
}

@Serializable(with = QuietReasonCodeDto.Serializer::class)
enum class QuietReasonCodeDto(override val wire: String) : WireEnum {
    LESS_CROWDED("less_crowded"), NEARBY("nearby"), SIMILAR_CATEGORY("similar_category"),
    MATCHES_THEME("matches_theme"), OPEN_NOW("open_now"), UNVERIFIED_CROWD("unverified_crowd"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<QuietReasonCodeDto>("QuietReasonCode", QuietReasonCodeDto.entries, QuietReasonCodeDto.UNKNOWN)
}

@Serializable(with = QuietAvailabilityDto.Serializer::class)
enum class QuietAvailabilityDto(override val wire: String) : WireEnum {
    AVAILABLE("available"), UNVERIFIED_ONLY("unverified_only"), NO_CANDIDATES("no_candidates"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<QuietAvailabilityDto>("QuietAvailability", QuietAvailabilityDto.entries, QuietAvailabilityDto.UNKNOWN)
}

@Serializable(with = SectionAvailabilityStatusDto.Serializer::class)
enum class SectionAvailabilityStatusDto(override val wire: String) : WireEnum {
    AVAILABLE("available"), UNAVAILABLE("unavailable"), PARTIAL("partial"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<SectionAvailabilityStatusDto>(
        "SectionAvailabilityStatus",
        SectionAvailabilityStatusDto.entries,
        SectionAvailabilityStatusDto.UNKNOWN,
    )
}

@Serializable(with = ExploreSectionKeyDto.Serializer::class)
enum class ExploreSectionKeyDto(override val wire: String) : WireEnum {
    NEARBY_FAVOURITES("nearby_favourites"), DISCOVER("discover"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<ExploreSectionKeyDto>("ExploreSectionKey", ExploreSectionKeyDto.entries, ExploreSectionKeyDto.UNKNOWN)
}

@Serializable(with = RankingBasisDto.Serializer::class)
enum class RankingBasisDto(override val wire: String) : WireEnum {
    COMMUNITY_FAVOURITES("community_favourites"), DISTANCE("distance"), THEME_THEN_DISTANCE("theme_then_distance"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<RankingBasisDto>("RankingBasis", RankingBasisDto.entries, RankingBasisDto.UNKNOWN)
}

@Serializable(with = HiddenGemsAccessDto.Serializer::class)
enum class HiddenGemsAccessDto(override val wire: String) : WireEnum {
    AVAILABLE("available"), PLUS_REQUIRED("plus_required"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<HiddenGemsAccessDto>("HiddenGemsAccess", HiddenGemsAccessDto.entries, HiddenGemsAccessDto.UNKNOWN)
}

/** `GET /search?type=` */
@Serializable(with = SearchTypeDto.Serializer::class)
enum class SearchTypeDto(override val wire: String) : WireEnum {
    ALL("all"), PLACE("place"), DESTINATION("destination"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<SearchTypeDto>("SearchType", SearchTypeDto.entries, SearchTypeDto.UNKNOWN)
}

/** `SearchResult.type` */
@Serializable(with = SearchResultTypeDto.Serializer::class)
enum class SearchResultTypeDto(override val wire: String) : WireEnum {
    PLACE("place"), DESTINATION("destination"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<SearchResultTypeDto>("SearchResultType", SearchResultTypeDto.entries, SearchResultTypeDto.UNKNOWN)
}

@Serializable(with = OpeningHoursStatusDto.Serializer::class)
enum class OpeningHoursStatusDto(override val wire: String) : WireEnum {
    VERIFIED("verified"), UNKNOWN_HOURS("unknown"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<OpeningHoursStatusDto>("OpeningHoursStatus", OpeningHoursStatusDto.entries, OpeningHoursStatusDto.UNKNOWN)
}

@Serializable(with = LocalAwarenessCategoryDto.Serializer::class)
enum class LocalAwarenessCategoryDto(override val wire: String) : WireEnum {
    TRANSPORT("transport"), EXPENSES("expenses"), FOOD("food"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<LocalAwarenessCategoryDto>(
        "LocalAwarenessCategory",
        LocalAwarenessCategoryDto.entries,
        LocalAwarenessCategoryDto.UNKNOWN,
    )
}

@Serializable(with = FlagReasonDto.Serializer::class)
enum class FlagReasonDto(override val wire: String) : WireEnum {
    INACCURATE("inaccurate"), OUTDATED("outdated"), OFFENSIVE("offensive"), SPAM("spam"),
    PERSONAL_INFO("personal_info"), INAPPROPRIATE_PHOTO("inappropriate_photo"), OTHER("other"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<FlagReasonDto>("FlagReason", FlagReasonDto.entries, FlagReasonDto.UNKNOWN)
}

@Serializable(with = ExperienceTagDto.Serializer::class)
enum class ExperienceTagDto(override val wire: String) : WireEnum {
    PEACEFUL("peaceful"), HIDDEN_GEM("hidden_gem"), WORTH_VISITING("worth_visiting"), OVERCROWDED("overcrowded"),
    DIFFICULT_TO_REACH("difficult_to_reach"), BEAUTIFUL_VIEWS("beautiful_views"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<ExperienceTagDto>("ExperienceTag", ExperienceTagDto.entries, ExperienceTagDto.UNKNOWN)
}

@Serializable(with = ReactionKindDto.Serializer::class)
enum class ReactionKindDto(override val wire: String) : WireEnum {
    SAME_EXPERIENCE("same_experience"), HELPFUL("helpful"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<ReactionKindDto>("ReactionKind", ReactionKindDto.entries, ReactionKindDto.UNKNOWN)
}

@Serializable(with = FootprintVisibilityDto.Serializer::class)
enum class FootprintVisibilityDto(override val wire: String) : WireEnum {
    PRIVATE("private"), COMMUNITY("community"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<FootprintVisibilityDto>("FootprintVisibility", FootprintVisibilityDto.entries, FootprintVisibilityDto.UNKNOWN)
}

/** `GET /footprints/community?sort=` */
@Serializable(with = CommunitySortDto.Serializer::class)
enum class CommunitySortDto(override val wire: String) : WireEnum {
    NEARBY("nearby"), RECENT("recent"), DISCOVERIES("discoveries"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<CommunitySortDto>("CommunitySort", CommunitySortDto.entries, CommunitySortDto.UNKNOWN)
}

@Serializable(with = BoundaryQualityDto.Serializer::class)
enum class BoundaryQualityDto(override val wire: String) : WireEnum {
    OFFICIAL("official"), OSM("osm"), BBOX_ONLY("bbox_only"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<BoundaryQualityDto>("BoundaryQuality", BoundaryQualityDto.entries, BoundaryQualityDto.UNKNOWN)
}

@Serializable(with = PackageKindDto.Serializer::class)
enum class PackageKindDto(override val wire: String) : WireEnum {
    BASEMAP_2D("basemap_2d"), TERRAIN_3D("terrain_3d"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<PackageKindDto>("PackageKind", PackageKindDto.entries, PackageKindDto.UNKNOWN)
}

/** Package entitlement and subscription tier: `free | plus`. */
@Serializable(with = TierDto.Serializer::class)
enum class TierDto(override val wire: String) : WireEnum {
    FREE("free"), PLUS("plus"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<TierDto>("Tier", TierDto.entries, TierDto.UNKNOWN)
}

@Serializable(with = TileTypeDto.Serializer::class)
enum class TileTypeDto(override val wire: String) : WireEnum {
    MVT("mvt"), PNG("png"), WEBP("webp"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<TileTypeDto>("TileType", TileTypeDto.entries, TileTypeDto.UNKNOWN)
}

@Serializable(with = TileEncodingDto.Serializer::class)
enum class TileEncodingDto(override val wire: String) : WireEnum {
    TERRARIUM("terrarium"), MAPBOX("mapbox"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<TileEncodingDto>("TileEncoding", TileEncodingDto.entries, TileEncodingDto.UNKNOWN)
}

@Serializable(with = AssetRoleDto.Serializer::class)
enum class AssetRoleDto(override val wire: String) : WireEnum {
    TILES("tiles"), STYLE("style"), GLYPHS("glyphs"), SPRITE("sprite"), ROUTING("routing"), RELIEF("relief"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<AssetRoleDto>("AssetRole", AssetRoleDto.entries, AssetRoleDto.UNKNOWN)
}

@Serializable(with = EntitlementCheckDto.Serializer::class)
enum class EntitlementCheckDto(override val wire: String) : WireEnum {
    NONE("none"), OFFLINE_ENTITLEMENT_PROOF("offline_entitlement_proof"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<EntitlementCheckDto>("EntitlementCheck", EntitlementCheckDto.entries, EntitlementCheckDto.UNKNOWN)
}

/** `TerrainManifestResponse.availability` */
@Serializable(with = AvailabilityDto.Serializer::class)
enum class AvailabilityDto(override val wire: String) : WireEnum {
    AVAILABLE("available"), UNAVAILABLE("unavailable"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<AvailabilityDto>("Availability", AvailabilityDto.entries, AvailabilityDto.UNKNOWN)
}

@Serializable(with = ConsentPurposeDto.Serializer::class)
enum class ConsentPurposeDto(override val wire: String) : WireEnum {
    COMMUNITY_SHARING("community_sharing"),
    CROWD_ALERTS("crowd_alerts"), PUSH_NOTIFICATIONS("push_notifications"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<ConsentPurposeDto>("ConsentPurpose", ConsentPurposeDto.entries, ConsentPurposeDto.UNKNOWN)
}

@Serializable(with = RoleDto.Serializer::class)
enum class RoleDto(override val wire: String) : WireEnum {
    ADMIN("admin"), REVIEWER("reviewer"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<RoleDto>("Role", RoleDto.entries, RoleDto.UNKNOWN)
}

@Serializable(with = TravelThemeDto.Serializer::class)
enum class TravelThemeDto(override val wire: String) : WireEnum {
    BEACH("beach"), MOUNTAIN("mountain"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<TravelThemeDto>("TravelTheme", TravelThemeDto.entries, TravelThemeDto.UNKNOWN)
}

@Serializable(with = AppearanceDto.Serializer::class)
enum class AppearanceDto(override val wire: String) : WireEnum {
    LIGHT("light"), DARK("dark"), SYSTEM("system"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<AppearanceDto>("Appearance", AppearanceDto.entries, AppearanceDto.UNKNOWN)
}

@Serializable(with = DistanceUnitDto.Serializer::class)
enum class DistanceUnitDto(override val wire: String) : WireEnum {
    KM("km"), MI("mi"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<DistanceUnitDto>("DistanceUnit", DistanceUnitDto.entries, DistanceUnitDto.UNKNOWN)
}

@Serializable(with = NotificationTypeDto.Serializer::class)
enum class NotificationTypeDto(override val wire: String) : WireEnum {
    CROWD_ALERT("crowd_alert"), CREATOR_APPLICATION("creator_application"), CREATOR_REWARD("creator_reward"),
    SUBSCRIPTION("subscription"), SUPPORT("support"), COMMUNITY("community"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<NotificationTypeDto>("NotificationType", NotificationTypeDto.entries, NotificationTypeDto.UNKNOWN)
}

@Serializable(with = SupportCategoryDto.Serializer::class)
enum class SupportCategoryDto(override val wire: String) : WireEnum {
    ACCOUNT("account"), BILLING("billing"), MAPS("maps"), CROWDS("crowds"), CONTENT("content"),
    PRIVACY("privacy"), CREATOR("creator"), OTHER("other"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<SupportCategoryDto>("SupportCategory", SupportCategoryDto.entries, SupportCategoryDto.UNKNOWN)
}

/** Plan kind and purchase kind: `subscription | trip_pass`. */
@Serializable(with = PlanKindDto.Serializer::class)
enum class PlanKindDto(override val wire: String) : WireEnum {
    SUBSCRIPTION("subscription"), TRIP_PASS("trip_pass"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<PlanKindDto>("PlanKind", PlanKindDto.entries, PlanKindDto.UNKNOWN)
}

@Serializable(with = MarketDto.Serializer::class)
enum class MarketDto(override val wire: String) : WireEnum {
    IN("IN"), INTL("INTL"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<MarketDto>("Market", MarketDto.entries, MarketDto.UNKNOWN)
}

@Serializable(with = EntitlementSourceDto.Serializer::class)
enum class EntitlementSourceDto(override val wire: String) : WireEnum {
    SUBSCRIPTION("subscription"), TRIP_PASS("trip_pass"), CREATOR_GRANT("creator_grant"), ADMIN_GRANT("admin_grant"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<EntitlementSourceDto>("EntitlementSource", EntitlementSourceDto.entries, EntitlementSourceDto.UNKNOWN)
}

@Serializable(with = EntitlementStatusDto.Serializer::class)
enum class EntitlementStatusDto(override val wire: String) : WireEnum {
    ACTIVE("active"), GRACE("grace"), ON_HOLD("on_hold"), PAUSED("paused"), EXPIRED("expired"),
    REVOKED("revoked"), REFUNDED("refunded"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<EntitlementStatusDto>("EntitlementStatus", EntitlementStatusDto.entries, EntitlementStatusDto.UNKNOWN)
}

@Serializable(with = PurchaseResultDto.Serializer::class)
enum class PurchaseResultDto(override val wire: String) : WireEnum {
    GRANTED("granted"), PENDING("pending"), NOT_ENTITLED("not_entitled"), ALREADY_PROCESSED("already_processed"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<PurchaseResultDto>("PurchaseResult", PurchaseResultDto.entries, PurchaseResultDto.UNKNOWN)
}

/** `Application.status` */
@Serializable(with = ApplicationStatusDto.Serializer::class)
enum class ApplicationStatusDto(override val wire: String) : WireEnum {
    PENDING("pending"), APPROVED("approved"), REJECTED("rejected"), WITHDRAWN("withdrawn"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<ApplicationStatusDto>("ApplicationStatus", ApplicationStatusDto.entries, ApplicationStatusDto.UNKNOWN)
}

/** `CreatorMe.application_status` (adds `none`). */
@Serializable(with = CreatorApplicationStatusDto.Serializer::class)
enum class CreatorApplicationStatusDto(override val wire: String) : WireEnum {
    NONE("none"), PENDING("pending"), APPROVED("approved"), REJECTED("rejected"), WITHDRAWN("withdrawn"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<CreatorApplicationStatusDto>(
        "CreatorApplicationStatus",
        CreatorApplicationStatusDto.entries,
        CreatorApplicationStatusDto.UNKNOWN,
    )
}

@Serializable(with = AudienceRangeDto.Serializer::class)
enum class AudienceRangeDto(override val wire: String) : WireEnum {
    UNDER_1K("under_1k"), FROM_1K_TO_10K("1k_10k"), FROM_10K_TO_50K("10k_50k"), FROM_50K_TO_100K("50k_100k"),
    FROM_100K_TO_500K("100k_500k"), OVER_500K("500k_plus"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<AudienceRangeDto>("AudienceRange", AudienceRangeDto.entries, AudienceRangeDto.UNKNOWN)
}

@Serializable(with = CreatorStatusDto.Serializer::class)
enum class CreatorStatusDto(override val wire: String) : WireEnum {
    ACTIVE("active"), SUSPENDED("suspended"), REVOKED("revoked"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<CreatorStatusDto>("CreatorStatus", CreatorStatusDto.entries, CreatorStatusDto.UNKNOWN)
}

@Serializable(with = EligibilityStatusDto.Serializer::class)
enum class EligibilityStatusDto(override val wire: String) : WireEnum {
    PENDING_REVIEW("pending_review"), APPROVED("approved"), REJECTED("rejected"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<EligibilityStatusDto>("EligibilityStatus", EligibilityStatusDto.entries, EligibilityStatusDto.UNKNOWN)
}

@Serializable(with = LedgerReasonDto.Serializer::class)
enum class LedgerReasonDto(override val wire: String) : WireEnum {
    QUALIFYING_FOOTPRINT("qualifying_footprint"), VERIFIED_REFERRAL("verified_referral"), REVERSAL("reversal"),
    ADJUSTMENT("adjustment"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<LedgerReasonDto>("LedgerReason", LedgerReasonDto.entries, LedgerReasonDto.UNKNOWN)
}

@Serializable(with = ReferralStatusDto.Serializer::class)
enum class ReferralStatusDto(override val wire: String) : WireEnum {
    JOINED("joined"), CONVERTED("converted"), REVERSED("reversed"), REJECTED("rejected"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<ReferralStatusDto>("ReferralStatus", ReferralStatusDto.entries, ReferralStatusDto.UNKNOWN)
}

/** `ProviderProduct.provider`, `VerifyPurchaseRequest.provider` (0.3.0 adds `demo`). */
@Serializable(with = PaymentProviderDto.Serializer::class)
enum class PaymentProviderDto(override val wire: String) : WireEnum {
    GOOGLE_PLAY("google_play"), DEMO("demo"), UNKNOWN(UNKNOWN_WIRE);
    object Serializer : WireEnumSerializer<PaymentProviderDto>("PaymentProvider", PaymentProviderDto.entries, PaymentProviderDto.UNKNOWN)
}

/** `EnvironmentInfo.mode` */
@Serializable(with = EnvironmentModeDto.Serializer::class)
enum class EnvironmentModeDto(override val wire: String) : WireEnum {
    DEMO("demo"), LIVE("live"), UNKNOWN(UNKNOWN_WIRE);
    object Serializer : WireEnumSerializer<EnvironmentModeDto>("EnvironmentMode", EnvironmentModeDto.entries, EnvironmentModeDto.UNKNOWN)
}

/** `DemoSignInRequest.account`, `DemoAccountInfo.key` */
@Serializable(with = DemoAccountKeyDto.Serializer::class)
enum class DemoAccountKeyDto(override val wire: String) : WireEnum {
    TRAVELLER("traveller"), PLUS("plus"), CREATOR("creator"), NEWCOMER("newcomer"), ADMIN("admin"), UNKNOWN(UNKNOWN_WIRE);
    object Serializer : WireEnumSerializer<DemoAccountKeyDto>("DemoAccountKey", DemoAccountKeyDto.entries, DemoAccountKeyDto.UNKNOWN)
}

/** `MediaOut.purpose`, upload `purpose` */
@Serializable(with = MediaPurposeDto.Serializer::class)
enum class MediaPurposeDto(override val wire: String) : WireEnum {
    FOOTPRINT("footprint"), LOCAL_AWARENESS("local_awareness"), UNKNOWN(UNKNOWN_WIRE);
    object Serializer : WireEnumSerializer<MediaPurposeDto>("MediaPurpose", MediaPurposeDto.entries, MediaPurposeDto.UNKNOWN)
}

/** `MediaOut.status` */
@Serializable(with = MediaStatusDto.Serializer::class)
enum class MediaStatusDto(override val wire: String) : WireEnum {
    PENDING_REVIEW("pending_review"), APPROVED("approved"), REJECTED("rejected"), REMOVED("removed"), UNKNOWN(UNKNOWN_WIRE);
    object Serializer : WireEnumSerializer<MediaStatusDto>("MediaStatus", MediaStatusDto.entries, MediaStatusDto.UNKNOWN)
}

/** `FootprintFlagRequest.reason` (no `outdated`, unlike Local Awareness flags). */
@Serializable(with = FootprintFlagReasonDto.Serializer::class)
enum class FootprintFlagReasonDto(override val wire: String) : WireEnum {
    INACCURATE("inaccurate"), OFFENSIVE("offensive"), SPAM("spam"), PERSONAL_INFO("personal_info"),
    INAPPROPRIATE_PHOTO("inappropriate_photo"), OTHER("other"), UNKNOWN(UNKNOWN_WIRE);
    object Serializer : WireEnumSerializer<FootprintFlagReasonDto>("FootprintFlagReason", FootprintFlagReasonDto.entries, FootprintFlagReasonDto.UNKNOWN)
}

@Serializable(with = AuthorizationStatusDto.Serializer::class)
enum class AuthorizationStatusDto(override val wire: String) : WireEnum {
    GRANTED("granted"),
    NOT_GRANTED("not_granted"),
    REVOKED("revoked"),
    REAUTHORIZATION_REQUIRED("reauthorization_required"),
    UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<AuthorizationStatusDto>("AuthorizationStatus", AuthorizationStatusDto.entries, AuthorizationStatusDto.UNKNOWN)
}

@Serializable(with = LocationPurposeDto.Serializer::class)
enum class LocationPurposeDto(override val wire: String) : WireEnum {
    NEARBY_DISCOVERY("nearby_discovery"),
    CROWD_INTELLIGENCE("crowd_intelligence"),
    UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<LocationPurposeDto>("LocationPurpose", LocationPurposeDto.entries, LocationPurposeDto.UNKNOWN)
}

@Serializable(with = StickerDto.Serializer::class)
enum class StickerDto(override val wire: String) : WireEnum {
    BEACH_SHACK("beach_shack"),
    CASH_PAYMENT("cash_payment"),
    CARD_PAYMENT("card_payment"),
    MOBILE_SIGNAL("mobile_signal"),
    WIFI("wifi"),
    WATER_BOTTLE("water_bottle"),
    COFFEE("coffee"),
    LOCAL_FOOD("local_food"),
    BUS("bus"),
    SCOOTER("scooter"),
    TAXI("taxi"),
    FERRY("ferry"),
    BICYCLE("bicycle"),
    WALKING_SHOES("walking_shoes"),
    TRAIL_SIGN("trail_sign"),
    PARKING("parking"),
    MOUNTAINS("mountains"),
    FOREST("forest"),
    BEACH("beach"),
    WATERFALL("waterfall"),
    LAKE("lake"),
    SUNSET("sunset"),
    RAIN("rain"),
    SUNSHINE("sunshine"),
    FOOTPRINTS("footprints"),
    MAP("map"),
    COMPASS("compass"),
    BINOCULARS("binoculars"),
    BACKPACK("backpack"),
    CAMPING("camping"),
    CAMERA("camera"),
    PICNIC("picnic"),
    RESTROOM("restroom"),
    FIRST_AID("first_aid"),
    ACCESSIBILITY("accessibility"),
    WASTE_BIN("waste_bin"),
    ECO_FRIENDLY("eco_friendly"),
    OPENING_HOURS("opening_hours"),
    CROWD("crowd"),
    QUIET_PLACE("quiet_place"),
    UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<StickerDto>("Sticker", StickerDto.entries, StickerDto.UNKNOWN)
}

/**
 * `DestinationSummary.boundary_type`, `DestinationDetail.boundary_type`, `BoundaryInfo.type` (0.5.0).
 * `mapped`: the venue's own OSM polygon. `associated`: a linked building or site outline. `none`: point only.
 */
@Serializable(with = BoundaryTypeDto.Serializer::class)
enum class BoundaryTypeDto(override val wire: String) : WireEnum {
    MAPPED("mapped"), ASSOCIATED("associated"), NONE("none"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<BoundaryTypeDto>("BoundaryType", BoundaryTypeDto.entries, BoundaryTypeDto.UNKNOWN)
}

/** `GET /destinations/{id}/boundary?detail=` and `DestinationBoundary.detail` (0.5.0). */
@Serializable(with = BoundaryDetailDto.Serializer::class)
enum class BoundaryDetailDto(override val wire: String) : WireEnum {
    SIMPLIFIED("simplified"), FULL("full"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<BoundaryDetailDto>("BoundaryDetail", BoundaryDetailDto.entries, BoundaryDetailDto.UNKNOWN)
}

/** `OsmObjectRef.osm_type` (0.5.0). */
@Serializable(with = OsmTypeDto.Serializer::class)
enum class OsmTypeDto(override val wire: String) : WireEnum {
    NODE("node"), WAY("way"), RELATION("relation"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<OsmTypeDto>("OsmType", OsmTypeDto.entries, OsmTypeDto.UNKNOWN)
}

/** `OsmObjectRef.role` (0.5.0). `merged`: a duplicate OSM object folded into this venue. */
@Serializable(with = OsmRoleDto.Serializer::class)
enum class OsmRoleDto(override val wire: String) : WireEnum {
    PRIMARY("primary"), MERGED("merged"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<OsmRoleDto>("OsmRole", OsmRoleDto.entries, OsmRoleDto.UNKNOWN)
}
