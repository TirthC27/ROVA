package com.rova.core.network.dto

import com.rova.core.network.call.CursorPageDto
import com.rova.core.network.call.FreshnessDto
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

// /local-awareness (quota fields: proposal CC-03), /footprints/community, /footprints

@Serializable
@SerialName("InsightCategory")
data class InsightCategoryDto(
    @SerialName("id") val id: String,
    @SerialName("label") val label: String,
)

@Serializable
@SerialName("InsightSource")
data class InsightSourceDto(
    @SerialName("name") val name: String,
    @SerialName("url") val url: String? = null,
)

/** Proposal CC-03. */
@Serializable
@SerialName("InsightQuota")
data class InsightQuotaDto(
    @SerialName("limit") val limit: Int,
    @SerialName("remaining") val remaining: Int,
    @SerialName("resets_at") val resetsAt: String? = null,
)

@Serializable
@SerialName("LocalAwarenessItem")
data class LocalAwarenessItemDto(
    @SerialName("id") val id: String,
    @SerialName("region_id") val regionId: String,
    @SerialName("region_name") val regionName: String? = null,
    @SerialName("category") val category: InsightCategoryDto,
    @SerialName("title") val title: String,
    @SerialName("summary") val summary: String? = null,
    @SerialName("body") val body: String? = null,
    @SerialName("photo") val photo: PhotoDto? = null,
    /** Proposal CC-03. */
    @SerialName("source") val source: InsightSourceDto? = null,
    @SerialName("published_at") val publishedAt: String? = null,
    /** Proposal CC-03. */
    @SerialName("as_of") val asOf: String? = null,
    /** Proposal CC-03. Absent means not flagged. */
    @SerialName("is_critical_safety") val isCriticalSafety: Boolean? = null,
)

@Serializable
@SerialName("LocalAwarenessFeed")
data class LocalAwarenessFeedDto(
    @SerialName("region_id") val regionId: String? = null,
    @SerialName("region_name") val regionName: String? = null,
    @SerialName("categories") val categories: List<InsightCategoryDto> = emptyList(),
    @SerialName("items") override val items: List<LocalAwarenessItemDto> = emptyList(),
    @SerialName("next_cursor") override val nextCursor: String? = null,
    /** Proposal CC-03. */
    @SerialName("quota") val quota: InsightQuotaDto? = null,
    /** Proposal CC-03. */
    @SerialName("can_refresh") val canRefresh: Boolean? = null,
    /** Proposal CC-03. */
    @SerialName("sources_available") val sourcesAvailable: Boolean? = null,
    /** Proposal CC-03. */
    @SerialName("as_of") override val asOf: String? = null,
    @SerialName("valid_until") override val validUntil: String? = null,
) : CursorPageDto<LocalAwarenessItemDto>, FreshnessDto

@Serializable
@SerialName("CommunityFootprint")
data class CommunityFootprintDto(
    @SerialName("id") val id: String,
    @SerialName("destination_id") val destinationId: String? = null,
    @SerialName("destination_name") val destinationName: String,
    @SerialName("region_name") val regionName: String? = null,
    @SerialName("author_display_name") val authorDisplayName: String? = null,
    @SerialName("note") val note: String? = null,
    @SerialName("photo") val photo: PhotoDto? = null,
    @SerialName("created_at") val createdAt: String,
)

@Serializable
@SerialName("CommunityFootprintPage")
data class CommunityFootprintPageDto(
    @SerialName("items") override val items: List<CommunityFootprintDto> = emptyList(),
    @SerialName("next_cursor") override val nextCursor: String? = null,
    @SerialName("as_of") override val asOf: String? = null,
    @SerialName("valid_until") override val validUntil: String? = null,
) : CursorPageDto<CommunityFootprintDto>, FreshnessDto

@Serializable
@SerialName("Footprint")
data class FootprintDto(
    @SerialName("id") val id: String,
    @SerialName("destination_id") val destinationId: String? = null,
    @SerialName("destination_name") val destinationName: String,
    @SerialName("note") val note: String? = null,
    @SerialName("photo") val photo: PhotoDto? = null,
    @SerialName("created_at") val createdAt: String,
    @SerialName("status") val status: String,
    @SerialName("points_awarded") val pointsAwarded: Int,
    @SerialName("rejection_reason") val rejectionReason: String? = null,
)

@Serializable
@SerialName("FootprintPage")
data class FootprintPageDto(
    @SerialName("items") override val items: List<FootprintDto> = emptyList(),
    @SerialName("next_cursor") override val nextCursor: String? = null,
) : CursorPageDto<FootprintDto>

@Serializable
@SerialName("FootprintCreateRequest")
data class FootprintCreateRequestDto(
    @SerialName("destination_id") val destinationId: String? = null,
    @SerialName("note") val note: String? = null,
)
