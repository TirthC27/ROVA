# Android and Cloud 1 handoff: regional destinations (PR #23)

State read from the remote on 2027-01-02. No Android code was changed, and nothing here ran on an Android build or
device. Android statements come from reading `origin/main`.

## Read first: main has moved past PR #23

`origin/main` (`7c5e2b4`, merge of PR #26) contains PR #21 (`7448ad3`), PR #23 only up to `44aecad`, and contract
**0.16.0**. The later PR #23 commits (classification import, rd06, `WishlistEntry.availability`, link checks, search
performance) are not on main. Use main's `docs/engineering/status/ANDROID_INTEGRATION_HANDOFF_0_16_0.md` for
everything up to 0.16.0. This document adds what PR #23 and the findings below still need.

## Android contract pin

File on every base: `android/contract/CONTRACT_PIN`.

| Base | Commit | Pinned version and SHA-256 | `contracts/openapi.yaml` there |
|---|---|---|---|
| `backend/perf-batch3` (PR #23's base) | `68cbe70` | 0.12.0, `4a1a37e3de9a22bc45e989d48bd36d26bf2ebc75b3bf2d39e87302e362b1a5fc` | 0.14.0, `a7aabd87…a43cb8b` |
| `integration/backend-0.14.0` | `e1aefb7` | same | 0.14.0, `a7aabd87…a43cb8b` |
| `main` | `7c5e2b4` | same | 0.16.0, `5032e8a6…d51252c` |

The pin matches none of these contracts. `verifyContractPin` (`android/core/network/build.gradle.kts`) runs before
`check` and that module's tests, so they should fail until Android re-pins. This comes from comparing hashes; Gradle
was not run. Main's 0.16.0 handoff still says Android pins 0.11.0, which is out of date.

## Saved destination unavailable

Message, exactly: **"This destination is currently unavailable."**

Handle both main's `destination_available` (required boolean, 0.16.0) and PR #23's `availability` (optional:
`available`, `temporarily_unavailable`, `withdrawn`, `merged`; not merged):

1. Remove a saved row only when `saved` is `false`. Never remove it because `destination` is null.
2. It is unavailable when `destination_available` is `false`, or `availability` is present and not `available`.
   Treat an unknown `availability` value as unavailable.
3. Keep the row and show the message. Do not open the detail page, navigate, or start Quiet Nearby or alerts from it.
4. Allow removal: `DELETE /wishlist/{destination_id}` returns 204 whatever the state.
5. Show the name from `destination`. If it is null, keep the local name; on a fresh install show only the message.
   Drop cached photo and crowd data in both cases. Today `OfflineFirstWishlistRepository.apply` keeps the old
   snapshot, photo and crowd included, when `destination` is null.
6. Call `GET /wishlist` **without `since`** when the Saved screen opens or refreshes. A destination changing state
   does not put its entry in the delta.
7. A footprint with `destination_available: false` shows the same message and stays editable and deletable.
8. Handle a null notification `deep_link`, a null Local Awareness `destination_id`, and a 404 from a destination
   link (same message). A crowd alert can still name an unavailable destination: keep it removable, do not link it.

Android DTO: add `destination_available`, and `availability` with a null default if it lands.

**The two backends disagree, and Cloud 1 must choose before they are joined:**

| Case | main (0.16.0) | PR #23 |
|---|---|---|
| Withdrawn from publication | historical summary, `false` | `destination: null` |
| Deactivated or unreassigned merge | historical summary, `false` | identity-only summary plus `availability` (null for a private residence) |
| Confirmed private residence, still active | full summary, `true` (filter off) | `destination: null`, `withdrawn` |
| Links and alerts dropped | merged, or hidden by the publication filter | any destination that cannot be opened |

Proposal: keep main's field and summary (the recorded owner decision), add `availability`, and withhold details of a
confirmed private residence, which the saved-destination requirement ("do not expose restricted destination
details") calls for.

## Consent generation (`consent_generation`)

Main's Android code has the field, stores it per queued event and drops mismatched events (`PresenceEngine.kt`,
`adopt`). It still needs device testing. The rules:

- Stamp each presence event with the value held when the observation was made. Never rewrite it. Omitted counts as 1.
- Adopt the value from `/me/location-authorization` or any presence response, and drop events stamped otherwise.
- On withdrawal, sign-out, account switch or deletion, clear the queue. Deliver an offline withdrawal before a new grant.
- `stale` and 403 (`location_authorization_required`, `age_confirmation_required`) are final. After a 403, stop
  until there is a new authorization.

## Superseded responses

`status: "superseded"` means the account already has a record at **another** venue with the same or a later
`observation_window`. Order is by window, not arrival. It is final: do not retry, show no error, and do not treat the
user as present at the event's venue. `PresenceEngine` already calls `leaveCurrent` for it. For screen loads, keep
discarding the result of a load that a newer one replaced, as `QuietNearbyViewModel` does.

## Distance

- `distance_m` is a straight line from the request's `lat`/`lon`. Quiet Nearby without a position measures it from
  the origin destination. `distance_from_origin_m` is always from the origin. Neither is travel distance or time.
- **FINDING-3500 (launch blocker, open).** With a hero, Android sends only `destination_id`, so each alternative's
  `distance_m` is from the hero. `NearbyTile` shows it as bare "x km", above Favourites tiles measured from the
  user's area. Show `distance_from_origin_m` with the existing, unused `qn_distance_from` ("2.3 km from <hero>").
  Optionally send `lat`/`lon` with `destination_id` for a device location (never a manual area) to get the user's
  own distance.

## Estimated crowd labelling

- `provider_live` is "Live". `estimated` from contributors is "Estimated". `predicted` is typical or predicted.
  `unavailable` never means quiet. Do not derive "quieter" from two levels; use `verification`.
- **FINDING-513 (partly open).** The hero badge already shows "Estimated" or "Typical" but no as-of time.
  `NearbyTile` (alternatives and favourites) shows the level with no estimate or typical qualifier. Add both.

## Duplicate recommendation behaviour

- Nothing is merged or deleted automatically. Name, distance, boundary or category similarity never moves user data.
- With PR #23, once a person confirms a duplicate and picks the record to keep, lists, search, maps and Quiet Nearby
  omit the other one while the kept one is active. It stays reachable by id. Until then both can appear.
- Saved items and footprints move only after an import marks the old record merged and a reviewer has named the
  survivor (main, `upsert.reassign_merged`). A `since` sync then returns the old id as a tombstone.
- **FINDING-3501.** The server returns one entry per place and never the origin. The client-added Explore card
  described earlier is not in main's code. Main's Favourites row excludes only the hero, by id, so a place can appear
  there and among the alternatives. Android should skip a favourite with the same id, or the same name within 300 m,
  as an alternative or the hero. Duplicate catalogue rows remain until reviewed.

## Refresh and request coordination

- **FINDING-524 (open).** Send `fetch=demand` only when the held condition is missing or past `valid_until`. Today
  `QuietNearbyViewModel` sends it on first load, `retry()` and `refresh()`, and `CrowdInsightsViewModel.loadCrowd`
  on every opening. Prefetch and automatic reloads stay `fetch=cache`.
- **FINDING-4000 (open).** The first Quiet Nearby render waits for the demand request. Load `fetch=cache`, publish,
  then send one demand request in the background and merge it. A timeout must not replace visible content. Backend
  provider calls are still sequential.
- Keep ETags for destination detail and boundary and send `If-None-Match`. With the publication filter on, revalidate
  every time.

## FINDING-510 (needs a product decision)

Explore maps the `discover` section into `discovery`, and no screen reads it. Decide whether to render it (Android
work) or drop it from the product. No backend change is required to render it.

## Cloud 1: joining PR #23 with main

1. **Migration.** `20270101_rd06_destination_classifications.py` (`down_revision = "rd05"`) adds the table
   `destination_classifications` and extends the `curation_changes.table_name` check. With main's `mrg01`
   (`0021`, `rd05`) that makes two heads. Assign a merge revision for `mrg01` and `rd06`, or re-point rd06 to
   `mrg01` before it is applied anywhere shared. Update the head assertions in `test_batch1_migrations`,
   `test_batch2_migrations`, `test_rdi_shared_interfaces` and `test_combined_migrations`.
2. **Conflicts** with `105d589` (`git merge-tree`): `crowds/engine.py`, `discovery/local_awareness.py`,
   `engagement/router.py`, `engagement/schemas.py`, `contracts/openapi.yaml`, `contracts/openapi.sha256`. Merge by
   hand: taking either side of the router loses work. Regenerate the contract.
3. **Contract.** `availability` needs a version after 0.16.0, new Android fixtures and a handoff line.
4. **Private residence after a merge.** Main's `reassign_merged` does not check suitability, so records of a
   confirmed private residence can move to a survivor nobody has reviewed. Local commit `01cfcb1` on
   `rdi-b3f-reassign-integration` holds them until the survivor has the same review. Re-apply that rule to main's
   reviewed-survivor query. Do not cherry-pick the branch's wiring (`72b43bd`): it uses the older OSM-reference rule.
5. **Survivor rule needs confirmation.** The regional requirement defines a definitive merge by a recorded OSM
   relationship. Main requires a reviewer's `duplicate` decision, because that relationship can come from name and
   distance de-duplication (commit `374900a`). The product owner should confirm main's stricter rule.
6. **`createFootprint` description** still says "radius + accuracy, max 200 m". Behaviour (FINDING-1007): the fix
   must be inside the boundary, or the radius when there is none; a fix coarser than 50 m must lie wholly inside.
7. **Dependency.** PR #23 adds `pyarrow==27.0.0` to the `ingest` group, the same pin as PR #25.

The publication filter stays off by default. Enabling it needs owner approval.
