# Crowd evidence from Agent H (for G, the crowd report owner)

Stored under TMP/H because Agent H's write scope for this phase does not include TMP/crowd/. Snapshot 21b66d1; fake BestTime client only.

- **Freshness values verified** (TEST-4008): contributor estimate valid 60.0 min after its window; BestTime live `as_of` = provider hour start, `valid_until` = hour end (≤ 60 min cap); source readings `valid_for_minutes` 5-240 enforced (4 and 241 rejected); expired `crowd_conditions` rows served as `unavailable/stale`. Details: `docs/audit/full-stack-integration/08-performance/DATA_FRESHNESS_AUDIT.md`.
- **Response vs item freshness** (TEST-4008): an Explore response had `stale_after` = generated + 300 s while an embedded crowd item was valid for 60 s. Android checks the item, so no current defect; relevant to FINDING-2503.
- **"Live" label age**: a BestTime live reading fetched at hh:05 stays `Live` until hh:59 (as_of = hour start). UI question for G/K.
- **Budget exhaustion shows typical** (TEST-4003): after the daily budget is used, a matched venue with expired live data returns `unavailable/budget_limited` with `typical` filled; Android shows `Typical(level, liveTemporarilyUnavailable=true)` (`Crowd.kt`, `budget_limited` is a temporary reason). FINDING-4001.
- **Hypothesis, not filed by H (TEST-4011 FAIL)**: the free alias rule `matching.are_aliases` returned true for venues 33 m apart named "Fort Number 00" / "Fort Number 17" and "Bastion 1" / "Bastion 2" (category fort). Such destinations would share one BestTime venue and show the same crowd reading. Real-world impact unknown (needs real catalogue names with numbers); G may decide whether it is a crowd-correctness finding.
- Quiet Nearby enrichment runs sequentially inside the request (8 calls max): FINDING-4000.
