package com.rova.core.network.dto

import kotlinx.serialization.Serializable
import kotlinx.serialization.SerialName

@Serializable
@SerialName("Catalogue")
data class RewardCatalogueDto(val balance: Int, val reserved: Int, val items: List<RewardDto>, val history: List<RewardHistoryDto>)

@Serializable
@SerialName("Item")
data class RewardDto(val code: String, val title: String, val price: Int, val conditions: String, val available: Boolean)

@Serializable
@SerialName("History")
data class RewardHistoryDto(val id: String, val title: String, val price: Int, val status: String,
                            @SerialName("created_at") val createdAt: String)

@Serializable
@SerialName("RequestOrder")
data class RewardOrderDto(val code: RewardCodeDto, val price: Int, val conditions: String,
                          val shipping: String? = null, val pages: List<List<String>>? = null)

@Serializable(with = RewardCodeDto.Serializer::class)
enum class RewardCodeDto(override val wire: String) : WireEnum {
    PLUS("plus"), BAG("bag"), BOOK("book"), HOTEL("hotel"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<RewardCodeDto>("RewardCode", RewardCodeDto.entries, RewardCodeDto.UNKNOWN)
}
