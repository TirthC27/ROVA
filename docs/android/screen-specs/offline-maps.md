# Screen spec: Offline Maps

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

Local `OfflinePackage` (state `INSTALLED`, region id, name, version, size on disk, installed at, boundary geometry). Manifest from `GET /api/v1/map-regions/{id}/manifest`: `bounds`, `geometry`, `version`, `format`, `size_bytes`, `checksum`, `download_url`, `attribution`, `license`, `entitlement`. Update availability: compare installed `version` with the manifest.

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
