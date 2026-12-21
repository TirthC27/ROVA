# Screen spec: Offline Maps

> [Owner UI rules](../OWNER_UI.md) take precedence over older design notes below. The private APK uses consumer-facing copy with no environment indicators.

Owner module: `feature/offlinemaps` (library, search, region selection, download, viewer, storage). Map rendering and package management in `core/maps` (MapLibre). Advanced 3D terrain is `feature/terrain` and Plus-only.

Inventory IDs:
- INV-OFF-01 Offline Maps tab, library with a downloaded region
- INV-OFF-02 Offline region search
- INV-OFF-03 Region selection and preview
- INV-OFF-04 Download progress
- INV-OFF-05 Library (older layout of INV-OFF-01, superseded)
- INV-OFF-06 Library empty

References:
- `ROVA_UI/main_screen/Rove Offline Maps_ South Goa-1.png` (991 × 1587, dated 2026-12-16 20:35; phone screen about 655 px wide, about 0.55 dp per px). This is the main-tab layout and is newer than the five flow boards.
- `ROVA_UI/Offline_Maps/01-empty-library.png` to `05-downloaded-library.png` (all dated 2026-12-16 15:43).
- `ROVA_UI/Offline_Maps/README.md` (binding).

Binding README text, quoted in full: "Flow: empty library → search destination → select area → download progress → downloaded library. Use the original PNGs as visual references, not app assets or static UI screenshots. Keep navigation consistent with Explore, Quiet Nearby and Group. Default to standard 2D; advanced 3D is Plus. Search must not assume a location or request GPS by default. Use real map tiles, geographical boundaries, provider attribution and calculated storage values. Example map artwork, distances, storage and download progress in mockups are illustrative. Remove the example search distance unless actual user location is available and permitted. Animate responsive organic map clipping without remounting the map."

README conflict: "Keep navigation consistent with Explore, Quiet Nearby and Group." KIRO_LOCAL: "No Group tab or other unapproved navigation." KIRO_LOCAL wins (rule 1). The bottom bar has three tabs: Explore, Quiet Nearby, Offline.

KIRO_LOCAL scope for this area: "Region selection, actual boundaries where available, preview, download progress, saved regions, offline map viewer, offline GPS, storage management". "Downloaded 2D maps work offline without live API". "Do not claim offline turn-by-turn routing unless real routing data and a verified local routing engine are available."

---

## INV-OFF-01 Offline Maps tab (library with a downloaded region)

Route `OfflineMapsRoute` (tab). Composable `OfflineMapsScreen`. Reference: `main_screen/Rove Offline Maps_ South Goa-1.png`.

### Layout (top to bottom)

1. **Header**, about 20 dp below the status bar, 18 dp inset: a dot-matrix "ROVA" wordmark (espresso dots) with a terracotta dot after the "A". Mockup mark (A-BRAND-01). This tab's reference has no bell and no avatar, unlike Explore and Quiet Nearby. Resolution: use the shared main header (INV-NAV-01) with bell and avatar on all three tabs, so Profile and Notifications are reachable from every tab. Owner to confirm (A-INV-14). A soft blush blob (#EAD6D1) decorates the top right corner.
2. **Title**, about 36 dp below: "Offline Maps" (bold sans about 30 sp espresso). Under the first letters, a short terracotta hand-drawn squiggle, about 42 × 4 dp, `primary`.
3. **Search field**, about 22 dp below: about 334 × 42 dp, fully rounded (21 dp), `surface` white 60%, no border. `Icons.Outlined.Search` 22 dp espresso at 16 dp inset, placeholder "Add a region" (regular about 15 sp `onSurfaceVariant` #8A7A74). Tapping opens search; the field does not take text here.
4. **Region card**, about 18 dp below: about 340 × 172 dp, organic blob outline (soft, uneven rounded edges, no straight sides), `surface` white 55%.
   - Map preview at the left, about 140 × 146 dp, clipped to an organic outline (README: "responsive organic map clipping"). In the reference this is an illustrated coast. Implementation: a MapLibre snapshot of the installed package clipped to the region boundary where available, otherwise to the organic outline.
   - A "Demo map" chip at the bottom left of the preview (white pill about 50 × 14 dp, about 8 sp). **Removed** (mockup label).
   - Title row: `Icons.Filled.CheckCircle` 22 dp `quietPositive` green (#6E9A4E) and the region name (bold about 20 sp espresso). `Icons.Filled.MoreVert` 22 dp espresso at the right.
   - Size: "62 MB" (regular about 14 sp `onSurfaceVariant`).
   - Button: "Open map" and `Icons.AutoMirrored.Outlined.ArrowForward`, pill about 128 × 34 dp, `primary` (#D2554B coral as drawn, approved Burnt Terracotta #BD623E or Deep terracotta #A9433E; Lane B to map), `onPrimary` semibold about 15 sp.
5. **Storage chip**, about 22 dp below the card, 18 dp inset: pill about 126 × 34 dp, sage container (#E3E6D6), `Icons.Outlined.Storage` 22 dp green (#5E7F3A) and "62 MB used" (regular about 15 sp espresso).
6. **Info button**, at the right edge about 160 dp below the storage chip: 22 dp white circle with `Icons.Outlined.Info` 14 dp grey. Purpose not drawn. Interim: shows map data provider attribution and licence (README: "provider attribution"). A-INV-17.
7. **Bottom navigation**. This reference draws a wave-topped bar (not a floating pill) with a small coral pill behind the selected icon and the label in coral. Resolution: the shared bar from INV-NAV-01 (floating pill, large selected pill with icon and label).

### Strings

| String | Kind | Notes |
|---|---|---|
| "Offline Maps" | static | Screen title (brand naming). |
| "Add a region" | static | Placeholder. |
| "South Goa" | server | `region.name` (stored with the package). |
| "62 MB" | computed | Actual installed size on disk (README: "calculated storage values"). |
| "Demo map" | removed | Mockup label. |
| "Open map" | static | |
| "62 MB used" | computed, static template | Sum of installed package sizes. Template "{size} used". |
| "Explore" / "Quiet Nearby" / "Offline" | static | Bottom bar. |

### Components

`RovaMainHeader`, `RovaBottomBar`, `RovaSearchField` (read-only launcher variant, proposed if not in the registry), `RovaOrganicCard` (proposed blob outline), `RovaOrganicMapClip` (proposed: clip shape animated without remounting the map), `RovaButton` (primary pill, trailing icon), `RovaInfoChip` (proposed), `RovaOverflowMenu`.

### Colours

Background `background` ivory-blush (#F3E7E4 as drawn). Card `surface` white 55%. Check icon and storage icon `quietPositive` green. Button `primary`. Title squiggle `primary`. Mountain: no reference. Mountain `primary` and background apply. The organic clipping stays.

### Icons

`Search`, `CheckCircle` (filled), `MoreVert`, `ArrowForward` (auto-mirrored), `Storage`, `Info`.

### Interactions and routes

| Element | Action |
|---|---|
| Search field | → `OfflineSearchRoute` |
| Region card or Open map | → `OfflineViewerRoute(regionId)`. Works with no network. |
| Overflow menu | Options are not drawn. Interim (KIRO_LOCAL "storage management"): "Delete" with a confirmation, and "Update" when the server reports a newer manifest version. Copy for both is missing (A-COPY-09). Delete is hard to reverse, so it always confirms. |
| Storage chip | Not drawn as interactive. Interim: → `OfflineStorageRoute`. A-INV-17. |
| Info button | Attribution and licence sheet. A-INV-17. |

### Backend fields

Local `OfflinePackage` (state `INSTALLED`, region id, name, version, size on disk, installed at, boundary geometry). The library works with no network and reads only local data.

Canonical 0.2.0 (revised): the manifest is `GET /api/v1/maps/regions/{region_id}/manifest` (user; Plus if the package entitlement is `plus`) → `PackageManifest {manifest_version, region (MapRegion), package_id, kind (basemap_2d | terrain_3d), version (integer), format (pmtiles), format_version, tile_type, tile_encoding, min_zoom, max_zoom, min_client_schema, total_size_bytes, data_as_of, entitlement (free | plus), attribution {text, license_name, license_url}, assets[ManifestAsset {role (tiles | style | glyphs | sprite), url, url_expires_at, size_bytes, sha256, content_type, details}], offline_policy {works_offline, requires_network: false, entitlement_check (none | offline_entitlement_proof), offline_routing: false}, generated_at}`. Files come from the signed, Range-capable `GET /api/v1/maps/files/{token}` (ADR-B010). Update availability: compare the installed `version` with `MapRegion.packages[kind = basemap_2d].version` from `GET /maps/regions/{id}` when online. The earlier path `/map-regions/{id}/manifest` and the fields `checksum`, `download_url`, `geometry` do not exist (per-asset `sha256` and `url`; boundary from `MapRegionDetail.boundary`).

### States

| State | Reference | Handling |
|---|---|---|
| Library with packages | shown | as above |
| Empty | `01-empty-library.png` (older) | INV-OFF-06 |
| Downloading in the library | not shown on this layout | Show the active download card from INV-OFF-04 at the top of the list. |
| Package update available | not shown | Copy gap A-COPY-09. |
| Package corrupt or failed checksum | not shown | Copy gap A-COPY-09. |
| Offline (O) | normal | The library and viewer work offline. Search and download need network: the search launcher shows the offline state when opened. |
| Storage low | not shown | Copy gap A-COPY-09. |
| L, ER | not shown | Library reads local data, so loading is brief. `RovaStateView(ERROR)` on a database read failure. |

---

## INV-OFF-02 Offline region search

Route `OfflineSearchRoute`. Composable `OfflineSearchScreen`. Reference: `Offline_Maps/02-search-destination.png` (941 × 1672, status bar "10:24" and "82%", about 0.38 dp per px). Dated 2026-12-16 15:43. No newer search reference exists.

### Layout (top to bottom)

1. **Header**, about 20 dp below the status bar, 56 dp tall:
   - Left, 18 dp inset: back button, a blush organic blob about 38 × 30 dp (#EBD5D0) holding `Icons.AutoMirrored.Filled.ArrowBack` 22 dp espresso. 48 dp target.
   - Centre: dot-matrix "ROVA" (espresso dots) with a sage swash underneath. Mockup mark: inner screens use the standard back/title toolbar with no logo (brand rules §5 "Search, destination details, maps, offline downloads: Standard back/title toolbar"). Interim: no brand mark here; the toolbar has no title text either, because none is drawn (A-INV-14).
   - Right, 18 dp inset: a blush blob button (about 36 dp) with `Icons.Outlined.LocationOn` 22 dp espresso. Purpose not drawn. Interpretation: "use my location" for nearby regions. README: "Search must not assume a location or request GPS by default." So the button requests location only when tapped (A-INV-17).
   - A sage blob bleeds in at the top-left corner and a blush blob at the right edge.
2. **Search field**, about 16 dp below: about 334 × 44 dp, fully rounded, white 70% with a soft shadow. `Icons.Outlined.Search` 24 dp espresso at 16 dp inset, the query (regular about 15 sp espresso) with a `primary` cursor, `Icons.Filled.Close` 22 dp at the right to clear. Focused on entry with the keyboard open.
3. **Results panel**: a white 45% sheet from the field down, with a wavy bottom edge, holding:
   - "Results (3)" (regular about 12 sp `onSurfaceVariant`), 22 dp inset, 14 dp below the field.
   - Rows, each about 52 dp tall, 14 dp apart: a 30 dp blush blob tile (#F1DCD6) with `Icons.Outlined.LocationOn` 18 dp `primary`; 14 dp gap; name (medium about 15 sp espresso) over a subtitle (regular about 12 sp `onSurfaceVariant`); `Icons.AutoMirrored.Filled.KeyboardArrowRight` 22 dp at the right.
4. **Below the panel**: a placeholder illustration (folded map with a `primary` pin inside a blush blob, about 84 × 66 dp) and the label "Demo map". This area is the map behind the flow (README: "Animate responsive organic map clipping without remounting the map"). Implementation: the MapLibre map stays mounted under the panel. "Demo map" is **removed** (mockup label). No illustration is drawn over a real map.
5. **Bottom bar**: four tabs including Group (removed). Use INV-NAV-01. Note: this inner screen draws a bottom bar; the other inner screens do not. Interim: show the shared bar on the Offline flow screens only if Lane A keeps the bar visible on inner screens of the Offline tab; NAVIGATION_ROUTES shows the bar only on tab roots, so it is hidden here (A-INV-14).

### Strings

| String | Kind | Notes |
|---|---|---|
| "ROVA" (dot matrix) | removed | Mockup mark; no logo on inner screens |
| "Goa" | user input | Query |
| "Results (3)" | static template, computed | "Results ({n})" with the number of items loaded. No total exists in `RegionPage`; with more pages the count reflects loaded items only. Owner to confirm (A-COPY-09). |
| "Goa, India" / "North Goa" / "South Goa" | server | `MapRegion.name`. |
| "State" | server | `MapRegion.kind` (for example `state`, `district`), shown through a client label map. Labels for each kind are not drawn beyond "State" (A-COPY-09). |
| "~3,702 km" | computed, conditional | README: "Remove the example search distance unless actual user location is available and permitted." Shown only with a permitted device location: distance from the device to the centre of `bounds`, prefixed "~". |
| "Goa, India" (subtitle) | **no contract field** | `MapRegion` has no parent or admin name, only `country_code`. Interim: the country name from `country_code` only (CC-18). |
| "example result" | removed | Mockup label |
| "Demo map" | removed | Mockup label |

### Interactions

| Element | Action | Target |
|---|---|---|
| Back | Pop | `OfflineMapsRoute` |
| Location button | Request permission if needed, then search regions around the device (`bbox` around the fix). Never automatic. | n/a |
| Search field | Debounced (about 300 ms) `GET /maps/regions?q=` | n/a |
| Clear | Clear the query and results | n/a |
| Result row | Open region selection | `OfflineRegionRoute(regionId = region.id)` |

### Contract data

`GET /api/v1/maps/regions?q=&bbox=&limit=&cursor=` (public) → `RegionPage {items[MapRegion {id, slug, name, kind, country_code, bounds (BBox), boundary_quality (official | osm | bbox_only), packages[PackageSummary {id, kind, version, size_bytes, entitlement, data_as_of, published_at}]}], next_cursor}`. Regions with no `basemap_2d` package can be listed but not downloaded (`404 package_not_available` on the manifest); show them disabled (copy missing, A-COPY-09).

### States

Idle (no query, recent searches not drawn: none shown), typing, loading, results, no results (copy missing), offline (search needs network: `RovaStateView(OFFLINE)` in the panel; the installed library stays reachable through Back), location denied (button shows the PD prompt; search by name still works), error.

### Mountain notes

No reference. Blob buttons and tiles use `surfaceSecondary` #DEE5DB; icons and the cursor use Mountain `primary`.

---

## INV-OFF-03 Region selection and preview

Route `OfflineRegionRoute(regionId: String)`; change proposed to `OfflineRegionRoute(regionId: String? = null)` so "Select area on map" (INV-OFF-06) can open it without a region (SCREEN_INVENTORY "Proposed route changes"). Composable `OfflineRegionScreen`. Reference: `Offline_Maps/03-select-region.png` (941 × 1672, status bar "10:24" and "92%", about 0.38 dp per px). Dated 2026-12-16 15:43.

### Layout

The screen is a full-height map with an organic clip and a floating left panel.

1. **Header**, about 18 dp below the status bar: back button at the left, a 40 dp white circle with a soft shadow and `Icons.AutoMirrored.Filled.ArrowBackIos` 20 dp espresso; centred dot-matrix "ROVA" in terracotta dots. Mockup mark: no logo on inner screens (as INV-OFF-02).
2. **Map**, MapLibre, clipped to an organic blob that fills the right two-thirds from below the header to above the bottom row, with a 3 dp ivory outline. README: "Animate responsive organic map clipping without remounting the map": the clip shape animates between INV-OFF-02, 03 and 04 while the same map instance stays mounted.
   - "Demo map" chip at the top right (white pill): **removed**.
   - Region boundary: `primary` 2 dp dashed outline (#D54B48 as drawn) with a translucent fill (`primary` 20%). From `MapRegionDetail.boundary` (GeoJSON MultiPolygon). When `boundary_quality = bbox_only`, draw the `bounds` rectangle instead (contract: "the app must show a rectangle"). Never a fake district outline (KIRO_LOCAL).
   - Region label pill at the boundary centroid: white pill with a `primary` pin icon 18 dp and the name (medium about 15 sp espresso).
   - Base-map labels ("Goa", "Panaji", "Vasco", "Margao", "Arabian Sea") come from the map style.
3. **Left panel**, an ivory-blush organic blob (#F6E5E1) on the left half from the header down to about 55% of the height, holding:
   - "Select area" (bold about 24 sp espresso), 20 dp inset.
   - "Choose a region to download for offline use." (regular about 14 sp `onSurfaceVariant`, two lines).
   - Search field, about 156 × 40 dp, fully rounded, 1 dp `outlineVariant`, `Icons.Outlined.Search` and the selected name with a clear ×.
   - Selected region row: blush pill about 150 × 40 dp (#F3D7D2), `Icons.Filled.LocationOn` 22 dp `primary`, name (medium about 16 sp), `Icons.Filled.Check` 20 dp `primary` at the right.
   - 1 dp divider.
   - Mode toggle: segmented pill about 116 × 36 dp, 1 dp border. "2D" and "3D Plus". The reference shows "3D Plus" selected (dark terracotta #A23A35 fill, ivory label); this selection is illustrative.
4. **Bottom row**, below the map: left, a 36 dp blush rounded-square tile with `Icons.Outlined.Download` 22 dp espresso, then "Estimated size" (regular about 13 sp `onSurfaceVariant`) over the size (bold about 24 sp espresso). Right: "Download" button, pill about 138 × 46 dp, `primary` (#C24A45 as drawn), `Icons.Outlined.Download` 22 dp and "Download" (semibold about 18 sp ivory).
5. Bottom bar with Group: removed; hidden on this inner screen (as INV-OFF-02).

### Strings

| String | Kind | Notes |
|---|---|---|
| "Select area" | static | |
| "Choose a region to download for offline use." | static | |
| "South Goa" | server | `MapRegionDetail.name` (search field, selected row, map label) |
| "2D" / "3D Plus" | static | "3D Plus" names the Plus terrain package. Brand naming: "ROVA Plus"; "3D Plus" is a toggle label as drawn. Keep. |
| "Estimated size" | static | |
| "62 MB" | server, formatted | `PackageSummary.size_bytes` of the `basemap_2d` package (2D), or the sum with the `terrain_3d` package (3D Plus). Formatted with the platform file-size formatter. README: "calculated storage values". |
| "Download" | static | |
| "Demo map" | removed | |

### Interactions

| Element | Action |
|---|---|
| Back | Pop to search (or the library) |
| Search field | Return to INV-OFF-02 with the query, map stays mounted |
| Selected row | No action drawn |
| Map | Pan and zoom. With `regionId = null`, tapping a region boundary selects it. Region shapes for a tap come from `GET /maps/regions?bbox=` for the viewport (A-INV-17). The map opens on a neutral default view or the last chosen area and never requests GPS by default (README). |
| 2D | Default (README: "Default to standard 2D") |
| 3D Plus | Entitled (`features.terrain_3d`): select; the size includes the terrain package; on download, both manifests are fetched (`GET /maps/terrain/manifest?region_id=`, `TerrainManifestResponse {availability, reason, manifest}`). When `availability = unavailable` (`no_terrain_package_for_region`, B-11): option disabled, reason copy missing (A-COPY-09). Not entitled: compact popup `PlusUpgradeRoute(feature = "TERRAIN_3D")`, selection stays 2D. |
| Download | Needs an account (manifest is `user`): signed-out users go to `SignInRoute` first. Fetch the manifest, check free space against `total_size_bytes` (low storage: copy missing), enqueue the WorkManager download, and switch this screen to the progress state (INV-OFF-04). Duplicate prevention: if the region is already queued or installed at the same version, open the library card instead. |

### Contract data

`GET /api/v1/maps/regions/{region_id}` (public) → `MapRegionDetail {id, slug, name, kind, country_code, bounds, boundary_quality, packages[PackageSummary], boundary (GeoJSON MultiPolygon | null), boundary_attribution}`. Show `boundary_attribution` with the map attribution when non-null. Manifest and files as INV-OFF-01.

### States

Loading region (map shows bounds first), boundary unavailable (`bbox_only`: rectangle, no claim of an actual boundary), no 2D package (Download disabled, copy missing), 3D unavailable, not entitled for 3D, offline (selection and download need network: `RovaStateView(OFFLINE)` over the panel; installed regions open in the viewer), signed out, low storage, error.

### Mountain notes

No reference. Mountain `primary` for the boundary, label pin, selected row, toggle and Download button. The boundary colour is a brand accent, not a crowd semantic, so it follows the theme.

---

## INV-OFF-04 Download progress

State of `OfflineRegionRoute` after Download (no separate route: the same map stays mounted, README). Also shown as the active download card at the top of the library (INV-OFF-01). Reference: `Offline_Maps/04-download-progress.png` (941 × 1672, status bar "10:24" and "87%"). Dated 2026-12-16 15:43.

### Layout

1. **Header**: dot-matrix "ROVA" at the left (mockup mark, removed on this inner screen) and a blush blob button with `Icons.Outlined.Person` 24 dp at the right. The person button is a profile shortcut that no other inner screen has. Not built (Profile is reached from the main header, INV-NAV-01; A-INV-14).
2. **Map**, full width from under the header to the sheet, with a wavy top clip edge. "Demo map" chip with a map icon (sage pill) at the top left: **removed**. Region fill `primary` 30% with a 2 dp solid `primary` outline (solid now, dashed during selection). Region label: `primary` filled pill with the name in white.
3. **Progress sheet**, a persistent bottom sheet with a wavy top edge, `surface` blush (#F6E5E1), drag handle 40 × 4 dp:
   - Name (bold about 26 sp espresso), 22 dp inset.
   - "Demo download" chip (sage pill with a download icon): **removed**.
   - Status line: "Downloading... " (regular about 17 sp) and the percentage (bold about 17 sp `primary`).
   - Bytes line: "24 of 62 MB" (regular about 14 sp `onSurfaceVariant`).
   - Progress ring at the right: about 84 dp, 8 dp stroke, `primary` arc on a `primary` 20% track, percentage centred (bold about 22 sp espresso).
   - Buttons, 16 dp below: "Pause" filled pill (about 150 × 46 dp, `primary`, `Icons.Filled.Pause` 22 dp and label) and "Cancel" outlined pill (same size, 1 dp `outlineVariant`, espresso label).
4. Bottom bar with Group: removed; hidden on this inner screen.

### Strings

| String | Kind | Notes |
|---|---|---|
| "South Goa" | server | Region name |
| "Downloading... " + "38%" | static + computed | Percentage = bytes downloaded ÷ `total_size_bytes`, from the real download. Never simulated (KIRO_LOCAL "No fake download progress"). |
| "24 of 62 MB" | computed, static template | "{done} of {total}" with the file-size formatter |
| "Pause" | static | Becomes resume when paused; resume label not drawn (A-COPY-09) |
| "Cancel" | static | |
| "Demo map", "Demo download" | removed | Mockup labels |

### Interactions

| Element | Action |
|---|---|
| Pause | Pause the WorkManager job; keep partial files for HTTP Range resume. State `PAUSED`. |
| Resume (paused) | Resume with Range from the stored offset. Expired signed URLs (`url_expires_at`, `403 download_link_expired`) trigger a fresh manifest. |
| Cancel | Confirm (hard to reverse for large downloads; copy missing), stop the job, delete partial files. State removed. |
| Back | Leave the screen; the download continues in the background with a system notification; the library shows the active card. |
| Completion | Verify every asset's `sha256`, install atomically, state `INSTALLED`, create the local "Offline map ready" inbox event (INV-PRF-05), return to the library. |

### States

`QUEUED`, `DOWNLOADING` (drawn), `PAUSED`, `VERIFYING`, `INSTALLED`, `FAILED` (checksum mismatch, network loss after retries, low storage) with retry, interrupted by process death (resumes from the persisted offset). Copy for every state except downloading is missing (A-COPY-09). Network loss: auto-pause and resume on connectivity (WorkManager constraint).

### Mountain notes

No reference. Mountain `primary` for the region fill, ring and Pause button.

---

## Offline viewer, storage and terrain

- `OfflineViewerRoute(regionId)` follows final Design 02 (middle), superseding A-INV-17 and older viewer designs. Show a full-bleed installed map with floating search, brand and downloaded region, 2D and Plus controls, compass, zoom, GPS, attribution and a curved destination sheet. Viewer search is local. [Verification and limits](../offline-viewer-verification.md).
- `OfflineStorageRoute`: no reference. Interim reach: the storage chip (INV-OFF-01). Layout not drawn (A-INV-17).
- `TerrainRoute(regionId)`: no reference shows a 3D terrain view. The 2D/3D toggle (INV-OFF-03) is the only drawn control. Advanced 3D terrain is not a trekking feature: no trail, elevation profile or breadcrumb UI (KIRO_LOCAL).

---

## INV-OFF-05 Library, older layout (superseded)

Reference: `Offline_Maps/05-downloaded-library.png` (941 × 1672, full-bleed screen with status bar "10:24" and "76%", about 0.38 dp per px). Dated 2026-12-16 15:43, older than INV-OFF-01.

It is the same layout as INV-OFF-01: dot-matrix "ROVA" with a terracotta dot, "Offline Maps" with the terracotta squiggle, the "Add a region" search field, the South Goa card with "Demo map", "62 MB", "Open map", overflow, and the "62 MB used" chip. Differences:
- The bottom bar has four tabs: "Explore" (compass icon), "Quiet Nearby" (pin icon), "**Group**" (people icon) and "Offline" (download icon, small coral pill behind the icon). **Group is removed** (KIRO_LOCAL). The compass-for-Explore and pin-for-Quiet-Nearby icons conflict with the newer main references (home for Explore, compass for Quiet Nearby). Newer wins (INV-NAV-01).
- No info button.

Not built separately. INV-OFF-01 is the build target.

---

## INV-OFF-06 Library empty

Route `OfflineMapsRoute`, empty state. Reference: `Offline_Maps/01-empty-library.png` (941 × 1672, status bar "10:24" and "92%", about 0.38 dp per px). Dated 2026-12-16 15:43. No newer empty-library reference exists.

### Layout (top to bottom)

1. **Header**: dot-matrix "ROVA" wordmark without the terracotta dot (mockup mark, A-BRAND-01), and `Icons.Filled.MoreVert` 24 dp espresso at the top right. Large blush blob at the top right corner. Resolution: shared main header (INV-NAV-01). The overflow menu has no drawn options and no counterpart in the newer INV-OFF-01. Not built (A-INV-17).
2. **Title**: "Offline Maps" (bold about 30 sp espresso), no squiggle in this board. Use the squiggle from the newer INV-OFF-01 so both states share one title.
3. **Search field**: about 334 × 42 dp, fully rounded, `surface` 60%, `Icons.Outlined.Search`, placeholder "Search a destination". The newer boards say "Add a region" for the same field. Resolution: "Add a region" in both states (newer reference, and the field searches regions). A-COPY-09 records the conflict.
4. **Empty card**, about 22 dp below: about 344 × 232 dp, organic blob outline, `surface` white 50%. A sage blob (#C9CCAE) tucks into the bottom-left corner and a blush blob (#E7CFCC) into the bottom-right.
   - Illustration, centred: a folded three-panel map in 2 dp espresso line art, about 100 × 74 dp, with two sage fills and a dashed path. No asset exists (A-INV-04). Interim: a vector drawable redrawn from the reference by Lane B, or `Icons.Outlined.Map` at 72 dp if the redraw is not approved.
   - Button, about 26 dp below: "Select area on map", pill about 182 × 36 dp, `primary` (#B9524D as drawn), semibold about 15 sp `onPrimary`.
5. **"Downloaded maps"** heading, about 36 dp below the card (bold about 18 sp espresso), and "No maps downloaded yet" below it (regular about 15 sp `onSurfaceVariant`).
6. **Bottom navigation**: this board shows four tabs including "Group" with a large blush pill around the selected Offline icon and label. **Group removed**. Use INV-NAV-01.

### Strings

| String | Kind | Notes |
|---|---|---|
| "Offline Maps" | static | |
| "Search a destination" | replaced | By "Add a region" (A-COPY-09). |
| "Select area on map" | static | |
| "Downloaded maps" | static | Section heading. The populated layout (INV-OFF-01) has no such heading. Shown only in the empty state, as drawn. |
| "No maps downloaded yet" | static | |
| "Group" | removed | Excluded feature. |

### Interactions

| Element | Action |
|---|---|
| Search field | → `OfflineSearchRoute` |
| Select area on map | → region selection map with no preselected region. `OfflineRegionRoute(regionId)` requires an id, so this needs a route change: proposed `OfflineRegionRoute(regionId: String? = null)` (see INV-OFF-03 and "Proposed route changes"). The map must not request GPS by default (README). It opens on a neutral default view or the last chosen area. |

### Colours

As INV-OFF-01. Sage blob #C9CCAE, blush blob #E7CFCC.

### Mountain notes

No reference. Mountain background, surface and `primary`. The sage and blush corner blobs become `secondary` (#DEE5DB) and `accentMuted` (#A5B299) tints. Lane B to confirm.
