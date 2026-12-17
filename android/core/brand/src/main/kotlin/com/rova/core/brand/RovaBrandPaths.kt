package com.rova.core.brand

/**
 * Single source of canonical ROVA brand geometry (docs/BLOCKERS.md A-BRAND-01, ADR-A103).
 *
 * THIS FILE IS THE ONE-FILE DROP-IN for the owner-approved masters: the angular ROVA symbol
 * and the custom wordmark (option 10). Nothing else in the app defines brand paths; every
 * brand component reads this object.
 *
 * Current state: the masters are NOT in the repository, so [symbol] and [wordmark] are null
 * and every brand component renders a labelled "BRAND ASSET PENDING" placeholder. Never type,
 * trace or guess a wordmark, and never substitute a generic mountain icon.
 *
 * To import the approved masters, replace this whole file with one that:
 *  1. sets [symbol] and [wordmark] from the approved SVG exports: viewBox width and height as
 *     the viewport, and every path `d` attribute copied verbatim (no rounding, simplifying,
 *     re-ordering, mirroring or hand edits). If an export uses transforms, convert it losslessly
 *     first (for example Android Studio's Vector Asset import) and copy the resulting pathData;
 *  2. sets [lockupGapRatio], [lockupWordmarkHeightRatio] and [clearSpaceRatio] from the approved
 *     lockup and clear-space specification, or leaves them null to keep the interim values;
 *  3. contains no placeholder marker line (the release check looks for it);
 * then set `approved=true` with `approvedBy`, `approvedOn` and `source` in
 * `core/brand/brand-masters.properties` and record the files in docs/android/BRAND_PROVENANCE.md.
 * `./scripts/gw.ps1 :core:brand:verifyBrandAssets` must then pass.
 */
object RovaBrandPaths {
    // BRAND_MASTER_PLACEHOLDER: delete this line when the approved masters are imported.

    /** Approved standalone symbol, or null until the master is imported. */
    val symbol: RovaBrandGeometry? = null

    /** Approved custom wordmark (option 10), or null until the master is imported. */
    val wordmark: RovaBrandGeometry? = null

    /** Gap between symbol and wordmark in the approved horizontal lockup, as a fraction of symbol height. */
    val lockupGapRatio: Float? = null

    /** Wordmark height in the approved horizontal lockup, as a fraction of symbol height. */
    val lockupWordmarkHeightRatio: Float? = null

    /** Approved minimum clear space around the mark, as a fraction of symbol height. */
    val clearSpaceRatio: Float? = null

    /** True once both masters are present. Placeholders render while this is false. */
    val hasApprovedMasters: Boolean get() = symbol != null && wordmark != null
}
