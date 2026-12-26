# Kiro Local prompt: Android update for API contract 0.8.0 (BestTime crowd data)

Copy the block below into Kiro Local.

---

Update the ROVA Android app to API contract **0.8.0**: `contracts/openapi.yaml`, sha256
`42fdb192d7e7427979ee94486ea76c9afc1c25d3756a2736e295de5af4d34e80`. The change is additive and every new field is
optional, so older builds keep working. Read `docs/backend/besttime/README.md` § 5 first.

**Constraints**
- Do not change any finalized UI design or layout; reuse the existing components and states.
- Do not add ROVA-generated crowd predictions, estimates, or fills for missing data.
- No new screens unless the spec already has a slot for them.

1. **DTOs and enums** (`core/network`)
   - `CrowdBasisDto`: add `PROVIDER_LIVE("provider_live")`. Keep `UNKNOWN` as the fallback.
   - `CrowdConditionDto`: add optional `source` (`rova` | `besttime`), `relative_busyness` (Int?) and
     `retrieved_at` (String?). Give each a default of `null` so older responses still decode.
   - Add `attributions` (default empty list) to `ConditionsResponseDto` and `HeatmapResponseDto`.
   - `HeatmapResponseDto`: add `provider_cells: List<ProviderHeatCellDto>` (default empty). Each cell has
     `destination_id`, `location`, `level`, `relative_busyness`, `as_of` and `valid_until`.
   - New DTO for `GET /api/v1/crowds/typical-week` (`TypicalWeekResponse`), with fields:
     - `status` (`available` | `unavailable`) and `reason`;
     - `data_type` (always `typical_week`), `source`, `timezone`, `retrieved_at`, `stale`;
     - `days[]`, each with `day` (0 = Monday), `hours[24]` of `{hour, relative_busyness?}`, `busy_hours`,
       `quiet_hours`, `quietest_open_hours`, `busiest_hours`, `opening[]` of `{opens, closes}`, and `open_24h`;
     - `today`, `dwell_time_minutes?`, `disclaimer` and `attributions`.
   - Update `contracts/openapi.sha256` pinning and the contract tests.

2. **Demand-based fetching**: the most important rule, because it controls provider cost.
   - Add `fetch: String? = null` to `CrowdService.getCrowdConditions`.
     - Send `fetch=demand` only when the user opens the crowd sheet (`CrowdInsightsViewModel`) for exactly
       **one** `destination_id`. The server returns 422 `demand_requires_single_destination` for anything else.
     - Never send it from `MapDiscoveryScreen`, list batches, search, autocomplete, prefetch or background refresh.
       Those calls keep the default, which reads the cache only.
   - Add `CrowdService.getTypicalWeek(destinationId, fetch)`.
     - Call it with `fetch=demand` only when the user opens the typical-week section of a destination.
     - Elsewhere, omit `fetch`.
   - Quiet Nearby: no client change. The server limits enrichment itself.
   - Do not retry `fetch=demand` automatically. Repeat it only on an explicit user action, such as reopening the
     sheet. A repeat within the same hour is served from the server cache.

3. **Live availability**
   - `status = estimated` with `basis = provider_live`:
     - Show the level as current crowding *relative to this place's usual peak*.
     - `relative_busyness` is a percentage of the venue's own busiest typical hour and may exceed 100. Never show
       it as a visitor count or as a share of capacity, and never compare it between venues.
     - Show `as_of` (start of the hour) and `valid_until`.
   - `status = unavailable`: show the existing "no current crowd information" state.
     - Never show low, quiet, zero, or a typical value labelled as live.
     - Map `reason` to existing copy: `closed` → "Closed now". `live_unavailable`, `unsupported_venue`,
       `ambiguous_match`, `insufficient_information` and `no_reliable_match` → no current data.
       `provider_outage` and `pending` → temporarily unavailable. `budget_limited` and `request_limited` →
       temporarily unavailable, try later. `provider_disabled` → no current data.
     - Any unknown reason → the generic unavailable state.
   - Heatmap: render `provider_cells` with the same level styling as `cells`, but mark them as provider data for
     attribution. They are cached only; the app never requests them per cell.

4. **Typical week**
   - Label it "Usually" or "Typical", never "Now" or "Live". Show the `disclaimer` text where the typical week is
     displayed.
   - Hours are venue-local. `relative_busyness = null` means usually closed; show it as closed, not as 0.
   - Highlight `today`.
   - If `stale = true`, show the existing "may be out of date" treatment.
   - `status = unavailable`: hide the chart and show the existing empty state. Never fill it with predictions.
   - Do not combine the typical week with live data in one number.

5. **Attribution**
   - Wherever BestTime-backed crowd or typical data appears, display each `attributions[].text`: crowd sheet,
     typical week, heatmap and Quiet Nearby. The text is currently "Foot traffic data: BestTime.app".
   - Keep the existing OSM attributions on Quiet Nearby. The response may now include both.

6. **Quiet Nearby**
   - Provider-backed alternatives arrive as `verified_low` with the reason text "Quieter than usual for this place
     right now (BestTime.app)". Display them as delivered.
   - Do not compute "quieter than" yourself.

7. **Tests**
   - DTO decoding: 0.7.0 fixtures and 0.8.0 fixtures (with and without the new fields).
   - Unknown `basis` and unknown `reason` values.
   - `fetch=demand` is sent only from the crowd sheet and the typical-week section, and never from the map or
     list paths (assert on the fake service).
   - Unavailable is never rendered as low.
   - A typical week with null hours renders those hours as closed.
   - Attribution is visible on every screen that shows provider data.

Report what changed, the test results, and the contract hash you pinned.
