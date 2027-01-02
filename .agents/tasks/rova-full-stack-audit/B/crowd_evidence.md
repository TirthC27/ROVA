# Crowd evidence from Agent B (for G, the crowd report owner)

(Stored under TMP/B because Agent B's write scope does not include TMP/crowd/.)

- Sources, precedence, thresholds and validity: docs/audit/full-stack-integration/02-backend/BUSINESS_LOGIC_INVENTORY.md "Crowd intelligence".
- Findings: FINDING-1002 (no producer by default), 1003 (predictions), 1004 (cross-venue relative comparison, TEST-1016),
  1005 (alerts never fire from BestTime, TEST-1025), 1006 (OSM hours labelled verified), 1010 (anonymous paid demand, TEST-1024), 1022.
- Checks that held in code and capture: unknown is never `low`; expired rows become `unavailable/stale`; BestTime forecast value is
  never published as live; closed (provider or verified hours) places are excluded from Quiet Nearby; lists/maps never call the provider.
- Watch: Explore embeds crowd conditions and says max_age 300 s while a condition may expire sooner; clients must use `valid_until`.
  `provider_live` has confidence = null. `/crowds/conditions` returns `unavailable/no_recent_data` for unknown destination ids (200).
