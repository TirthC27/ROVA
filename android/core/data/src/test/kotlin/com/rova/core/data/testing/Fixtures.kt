package com.rova.core.data.testing

/**
 * Contract 0.2.0 response bodies for repository tests. `RovaJson` decodes with
 * `explicitNulls = true`, so every nullable property is written out, as the server does.
 */
object Fixtures {
    const val GENERATED_AT = "2026-12-17T09:58:00Z"
    const val AS_OF = "2026-12-17T09:55:00Z"
    const val STALE_AFTER = "2026-12-17T10:15:00Z"

    private fun q(value: String?): String = value?.let { "\"$it\"" } ?: "null"

    fun freshness(asOf: String? = AS_OF, staleAfter: String? = STALE_AFTER, maxAgeSeconds: Long = 900) =
        """{"generated_at":"$GENERATED_AT","as_of":${q(asOf)},"stale_after":${q(staleAfter)},"max_age_seconds":$maxAgeSeconds}"""

    fun crowd(id: String, status: String = "estimated", level: String? = "low") =
        """{"destination_id":"$id","status":"$status","level":${q(level)},"basis":"rova_contributor_sample","estimated_visitors":null,""" +
            """"confidence":"medium","reason":null,"as_of":"2026-12-17T09:50:00Z","valid_until":"2026-12-17T10:20:00Z"}"""

    fun photo(id: String = "p1") =
        """{"id":"$id","url":"https://img.example/$id.jpg","thumbnail_url":"https://img.example/$id-t.jpg","width":1200,"height":800,""" +
            """"author":"A. Photographer","attribution":{"source_name":"Wikimedia Commons","license_name":"CC BY 4.0",""" +
            """"license_url":"https://creativecommons.org/licenses/by/4.0/","text":"Photo: A. Photographer, CC BY 4.0","source_url":null}}"""

    const val PLACE = """{"id":"place-south-goa","name":"South Goa","admin_name":"Goa","country_code":"IN","kind":"district"}"""

    fun summary(id: String, name: String = "Cola Beach", distance: Double? = 1234.5, hiddenGem: Boolean = false) =
        """{"id":"$id","name":"$name","category":"beach","category_label":"Beach","location":{"lat":15.0451,"lon":74.0234},""" +
            """"place":$PLACE,"country_code":"IN","distance_m":${distance ?: "null"},"primary_photo":${photo("photo-$id")},""" +
            """"is_hidden_gem":$hiddenGem,"crowd":${crowd(id)}}"""

    fun explore(vararg ids: String, origin: Boolean = true) =
        """{"origin":${if (origin) """{"lat":15.299,"lon":74.124}""" else "null"},"place":$PLACE,"sections":[""" +
            """{"key":"nearby_favourites","title":"Nearby favourites","ranking_basis":"community_favourites",""" +
            """"availability":{"status":"available","reason":null},"items":[${ids.joinToString(",") { summary(it) }}]},""" +
            """{"key":"discover","title":"Discover","ranking_basis":"theme_then_distance",""" +
            """"availability":{"status":"available","reason":null},"items":[]}],"hidden_gems":"plus_required","freshness":${freshness()}}"""

    fun destinationDetail(id: String, name: String = "Cola Beach", hiddenGem: Boolean = false) =
        """{"id":"$id","name":"$name","category":"beach","category_label":"Beach","location":{"lat":15.0451,"lon":74.0234},""" +
            """"place":$PLACE,"country_code":"IN","distance_m":null,"primary_photo":${photo("photo-$id")},"is_hidden_gem":$hiddenGem,""" +
            """"crowd":${crowd(id)},"description":"A quiet lagoon beach.","description_attribution":null,"photos":[],""" +
            """"opening_hours":{"status":"unknown","timezone":null,"weekly":[],"open_now":null,"verified_at":null,"source_name":null},""" +
            """"provenance":{"source_name":"Wikidata","license_name":"CC0","license_url":null,"text":"Data: Wikidata","source_url":null},""" +
            """"related":[],"navigation":{"destination":{"lat":15.0451,"lon":74.0234},"geo_uri":"geo:15.0451,74.0234","offline_routing_available":false},""" +
            """"in_wishlist":false,"updated_at":"2026-12-01T00:00:00Z"}"""

    fun destinationPage(vararg ids: String, next: String? = null, distance: Double? = 1234.5) =
        """{"items":[${ids.joinToString(",") { summary(it, distance = distance) }}],"next_cursor":${q(next)},"freshness":${freshness()}}"""

    fun searchPage(vararg ids: String, next: String? = null) =
        """{"query":"cola","items":[${ids.joinToString(",") { """{"type":"destination","destination":${summary(it)},"location":{"lat":15.0451,"lon":74.0234},"score":0.9}""" }}],""" +
            """"next_cursor":${q(next)}}"""

    fun tip(id: String, validUntil: String = "2027-01-10T00:00:00Z", up: Int = 3) =
        """{"id":"$id","category":"transport","category_label":"Transport","title":"Last bus at 7 pm","body":"The last bus leaves at 7 pm.",""" +
            """"location_label":"Canacona bus stand","location":{"lat":15.011,"lon":74.045},"place":$PLACE,"destination_id":null,""" +
            """"photo_url":null,"author":{"display_name":"Asha"},"location_verified":true,"votes":{"up":$up,"down":0,"my_vote":null},""" +
            """"created_at":"2026-12-10T08:00:00Z","valid_until":"$validUntil","is_mine":false}"""

    fun tipFeed(vararg tips: String, next: String? = null) =
        """{"categories":[{"code":"transport","label":"Transport"},{"code":"food","label":"Food"}],"items":[${tips.joinToString(",")}],""" +
            """"next_cursor":${q(next)},"coverage":"community_reports","freshness":${freshness()}}"""

    fun communityFootprint(id: String, destinationId: String = "d1") =
        """{"id":"$id","destination":${summary(destinationId)},"experience_tags":["peaceful"],"review":"Calm in the morning.",""" +
            """"photo_url":null,"verified":true,"visited_on":"2026-12-12","same_experience_count":2,"helpful_count":1,"my_reactions":[]}"""

    fun communityPage(vararg ids: String, next: String? = null) =
        """{"items":[${ids.joinToString(",") { communityFootprint(it) }}],"next_cursor":${q(next)},"freshness":${freshness()}}"""

    fun footprint(id: String, destinationId: String = "d1") =
        """{"id":"$id","destination":${summary(destinationId)},"visited_at":"2026-12-12T08:00:00Z","location_verified":true,""" +
            """"visibility":"community","experience_tags":["peaceful"],"review":null,"photo_url":null,"points_awarded":1,""" +
            """"same_experience_count":0,"helpful_count":0,"created_at":"2026-12-12T08:01:00Z"}"""

    fun wishlistEntry(id: String, saved: Boolean = true, updatedAt: String = "2026-12-17T09:00:00Z", name: String = "Cola Beach") =
        """{"destination_id":"$id","saved":$saved,"updated_at":"$updatedAt","destination":${if (saved) summary(id, name = name) else "null"}}"""

    fun wishlistPage(vararg entries: String, next: String? = null, syncToken: String = "2026-12-17T10:00:00Z") =
        """{"items":[${entries.joinToString(",")}],"next_cursor":${q(next)},"sync_token":"$syncToken"}"""

    fun notification(id: String, read: Boolean = false, createdAt: String = "2026-12-17T09:00:00Z") =
        """{"id":"$id","type":"crowd_alert","title":"Cola Beach is quiet now","body":"Crowd level is low.",""" +
            """"deep_link":"rova://destinations/d1","data":{"destination_id":"d1","level":"low"},"created_at":"$createdAt",""" +
            """"read_at":${if (read) "\"2026-12-17T09:30:00Z\"" else "null"}}"""

    fun notificationPage(vararg items: String, unread: Int, next: String? = null) =
        """{"items":[${items.joinToString(",")}],"next_cursor":${q(next)},"unread_count":$unread}"""

    const val NOTIFICATION_PREFS =
        """{"push_enabled":true,"crowd_alerts":true,"community_activity":false,"creator_updates":true,"subscription_updates":true,""" +
            """"quiet_hours_start":"22:00","quiet_hours_end":"07:00","timezone":"Asia/Kolkata"}"""

    fun preferences(theme: String? = "beach", appearance: String = "system") =
        """{"travel_theme":${q(theme)},"appearance":"$appearance","locale":"en-IN","distance_unit":"km","updated_at":"2026-12-17T09:00:00Z"}"""

    fun me(name: String? = "Asha", contributionGranted: Boolean = false, theme: String? = "beach") =
        """{"id":"u1","display_name":${q(name)},"email":"asha@example.com","setup_required":false,"onboarding_completed_at":null,""" +
            """"created_at":"2026-12-01T00:00:00Z","roles":[],"is_creator":false,"preferences":${preferences(theme)},""" +
            """"consents":[],"location_authorization":{"required_disclosure_version":null,"purposes":[],"updated_at":null,"status":"${if (contributionGranted) "granted" else "revoked"}","crowd_contribution_active":$contributionGranted,"disclosure_version":"2026-12"}}"""

    private const val SHA = "0000000000000000000000000000000000000000000000000000000000000000"

    fun region(id: String = "r-south-goa") =
        """{"id":"$id","slug":"south-goa","name":"South Goa","kind":"district","country_code":"IN",""" +
            """"bounds":{"min_lon":73.9,"min_lat":14.9,"max_lon":74.3,"max_lat":15.4},"boundary_quality":"osm",""" +
            """"packages":[{"id":"pkg-1","kind":"basemap_2d","version":20261217,"size_bytes":5000,"entitlement":"free","data_as_of":null,"published_at":null}]}"""

    fun regionPage(vararg ids: String, next: String? = null) =
        """{"items":[${ids.joinToString(",") { region(it) }}],"next_cursor":${q(next)}}"""

    fun manifest(tilesUrl: String, expiresAt: String = "2026-12-17T10:10:00Z", entitlement: String = "free", kind: String = "basemap_2d") =
        """{"manifest_version":1,"region":${region()},"package_id":"pkg-1","kind":"$kind","version":20261217,"format":"pmtiles",""" +
            """"format_version":3,"tile_type":"mvt","tile_encoding":null,"min_zoom":0,"max_zoom":15,"min_client_schema":1,""" +
            """"total_size_bytes":5000,"data_as_of":"2026-12-01T00:00:00Z","entitlement":"$entitlement",""" +
            """"attribution":{"text":"© OpenStreetMap contributors","license_name":"ODbL","license_url":null},"assets":[""" +
            """{"role":"tiles","url":"$tilesUrl","url_expires_at":"$expiresAt","size_bytes":4000,"sha256":"${SHA.replace('0', 'A')}",""" +
            """"content_type":"application/vnd.pmtiles","details":{}},""" +
            """{"role":"glyphs","url":"$tilesUrl-glyphs","url_expires_at":"$expiresAt","size_bytes":1000,"sha256":"$SHA",""" +
            """"content_type":"application/x-protobuf","details":{"path":"Noto Sans Regular/0-255.pbf"}},""" +
            """{"role":"future_role","url":"$tilesUrl-x","url_expires_at":"$expiresAt","size_bytes":1,"sha256":"$SHA","content_type":"x","details":{}}],""" +
            """"offline_policy":{"works_offline":true,"requires_network":false,"entitlement_check":"none","offline_routing":false},""" +
            """"generated_at":"2026-12-17T10:00:00Z"}"""

    fun plans(market: String = "IN") =
        """{"market":"$market","plans":[{"code":"plus_monthly_in","name":"ROVA Plus","kind":"subscription","market":"$market",""" +
            """"price":{"amount_minor":49900,"currency":"INR"},"billing_period":"P1M","unit":null,"min_units":null,"max_units":null,""" +
            """"purchasable":true,"unavailable_reason":null,"provider_products":[{"provider":"google_play","product_id":"rova_plus","base_plan_id":"monthly"}]}],""" +
            """"billing_account_id":"acct-obfuscated"}"""

    const val ENTITLEMENTS_PLUS =
        """{"tier":"plus","plus_until":"2027-01-17T00:00:00Z","features":{"hidden_gems":true,"terrain_3d":true,"crowd_predictions":true},""" +
            """"entitlements":[],"offline_proof":"jwt","offline_valid_until":"2026-12-24T00:00:00Z","as_of":"2026-12-17T10:00:00Z","simulated":false}"""

    const val VERIFY_GRANTED = """{"result":"granted","purchase_state":"purchased","entitlements":$ENTITLEMENTS_PLUS}"""

    fun creatorMe(creator: Boolean = false) =
        """{"application_status":"${if (creator) "approved" else "none"}","application":null,""" +
            """"creator":${if (creator) """{"id":"c1","referral_code":"ASHA-GOA","status":"active","approved_at":"2026-12-01T00:00:00Z","plus_included":true}""" else "null"},""" +
            """"programme":{"capacity":100,"active_creators":12,"is_full":false,"terms_version":"2026-12","terms_url":null,"trip_threshold":2500}}"""

    fun rewards(balance: Int = 3, next: String? = null) =
        """{"points_balance":$balance,"recent_entries":[{"id":1,"delta":1,"reason":"qualifying_footprint","source_type":"footprint","created_at":"2026-12-12T08:01:00Z"}],""" +
            """"next_cursor":${q(next)},"is_creator":false,"active_paying_subscribers":null,"trip_threshold":2500,"remaining_to_threshold":null,""" +
            """"eligibility":null,"note":"Rewards are reviewed manually. Nothing is booked or paid automatically."}"""

    const val REFERRALS =
        """{"referral_code":"ASHA-GOA","joined":5,"subscribed":2,"active_paying_subscribers":2,""" +
            """"items":[{"status":"converted","attributed_at":"2026-12-02T00:00:00Z","converted_at":"2026-12-03T00:00:00Z"}],"next_cursor":null}"""

    fun conditions(vararg ids: String) = """{"items":[${ids.joinToString(",") { crowd(it) }}],"freshness":${freshness()}}"""

    fun alert(id: String, destinationId: String = "d1", trigger: String = "low") =
        """{"id":"$id","destination_id":"$destinationId","destination_name":"Cola Beach","trigger_level":"$trigger",""" +
            """"created_at":"2026-12-17T09:00:00Z","last_notified_at":null}"""

    const val CONTACT = """{"support_email":"help@rova.example","travel_agency_email":null,"help_topics":["Offline maps"]}"""
}
