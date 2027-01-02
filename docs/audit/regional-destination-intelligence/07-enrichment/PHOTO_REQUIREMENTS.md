# Photo requirements

Agent G. See `DESTINATION_CONTENT_REQUIREMENTS.md` for scope and conventions. Sources S1 to S12 are listed in `CONTENT_SOURCING_STRATEGY.md`.

## 1. Count per destination

| | Images | Why |
|---|---|---|
| Minimum to publish | 1 | Every surface except the detail pager shows one image (`primary_photo`, lowest `position`) |
| Recommended for wave A | 3 | The detail hero is a pager over all photos (`feature/destination/DestinationScreen.kt:399-408`): wide view, a recognisable feature, and what a visitor sees on arrival |
| Upper bound at launch | 5 | More adds curation and storage with no surface that needs it |

Wave A at 3 photos is 162 images (54 minimum). ESTIMATED. Current count: 0 (VERIFIED).

## 2. Surfaces and slot shapes

Sizes are computed from the layout code for two assumed content areas, 360x700 dp and 412x815 dp. ESTIMATED; no device or emulator was used (`agent-g/slots.py`). All photo slots use centre crop.

| Surface | Slot (dp), 360x700 | Aspect ratio | Pixels wide at 3x | URL used |
|---|---|---|---|---|
| Quiet Nearby hero (curved frame) | 336 x 202 | 1.6 to 1.7 | 1,000 to 1,150 | `thumbnail_url`, else `url` |
| Quiet Nearby favourite tile | about 108 x 72 | 1.3 to 1.5 | 320 to 370 | same |
| Quiet Nearby alternative tile | about 165 x 68 | 2.1 to 2.4 | 500 to 570 | same |
| Detail hero | 356 x 189 | 1.85 to 1.9 | 1,070 to 1,220 | original only if slot and photo are both over 1,280 px, else thumbnail (`DestinationVisuals.kt:140-160`) |
| Related card on details | 161 x 91 | 1.76 (2.03 compact) | 480 to 560 | thumbnail |
| Wishlist featured cover | 328 x 160 | 2.05 to 2.4 | 980 to 1,140 | thumbnail |
| Wishlist row | 114 x 98 | 1.16 | 340 | thumbnail |
| Map discovery card | 124 x 138 | 0.9 (portrait) | 370 to 430 | thumbnail |
| Explore hero (Hidden Gem, deferred) | full width, about 1.3 | 1.3 | 1,000+ | thumbnail |
| Search results | no image | – | – | – |
| Map preview on details | no image | – | – | – |

On a very small content area (320x540) the Quiet Nearby tiles flatten to about 3.7:1 to 3.9:1.

## 3. Master image specification (recommendation)

| Item | Value | Reason |
|---|---|---|
| Orientation and ratio | Landscape 3:2 | One file is cropped to ratios from 0.9 to 2.4. 3:2 loses the least across them |
| Composition | Subject inside the central 60 % of width and height | Survives both the portrait map card and the 2.4:1 strips |
| Original | 2,048 px long edge (minimum 1,600 x 1,067) | Matches the existing media limit (`core/config.py:186`); enough for 4x screens |
| Thumbnail | 1,280 px wide | The detail hero falls back to it on most phones, so a smaller thumbnail would be upscaled. Matches the ingestion job (`discovery/ingestion.py:216`) and a Wikimedia standard size (S7) |
| Format | WebP (lossy, quality about 75 to 80) or JPEG q80 to 85 | `minSdk` 33 decodes WebP and AVIF. WebP is 25 to 34 % smaller than JPEG at similar quality (S4) |
| Target weight | thumbnail 120 to 300 KB; original 300 to 700 KB | ESTIMATED. The five demo files in `android/app/src/demo/assets/nearby` are 51 to 461 KB at 500 to 1,280 px wide (measured) |
| Metadata | strip EXIF and GPS before publishing | The upload pipeline already does this for user photos (`media/service.py:1-60`); editorial files need the same |
| Editing | crop, level and exposure only | No composites, no added crowds or removed crowds. For CC BY and BY-SA, indicate changes (S6) |
| Content | the labelled place itself; no identifiable people as the subject; no watermarks | Product rule: "Only real, licensed photos of the labelled place" (`core/model/.../Common.kt:80`) |

The schema holds two URLs (`url`, `thumbnail_url`). Small tiles therefore download the 1,280 px file. A third, 500 px variant would cut list transfer by roughly two thirds (ESTIMATED from pixel area and typical compression) but needs a contract change. Not required for launch.

## 4. Attribution on screen (defect, latent until photos exist)

| Surface | Photo credit shown? | Evidence |
|---|---|---|
| Detail hero | Yes, behind an info button | `DestinationScreen.kt:410-437` |
| Hidden Gems stack (deferred) | Yes, button | `feature/hiddengems/HiddenGemsScreen.kt:315, 356` |
| Quiet Nearby hero and tiles | **No** | `QuietNearbyScreen.kt:496, 571`: photos are filtered to credited ones, but `Photo.creditText()` (`CrowdFacts.kt:51`) is never called |
| Related cards, wishlist, map card, Explore hero | **No** | `DestinationScreen.kt:379`, `WishlistScreen.kt:222-226`, `MapDiscoveryScreen.kt:341`, `ExploreScreen.kt:245-290` |

STATICALLY VERIFIED. Most open photo licences in use (CC BY, CC BY-SA) require credit and a licence link (S5, S6). CC licences accept any reasonable manner; whether a credit one tap away on the detail page covers thumbnails elsewhere is a legal question (HYPOTHESIS). `docs/android/API_CONSUMPTION.md:233` states "Photos only with their credit".

Ways to close it, for the product owner: (a) show a small credit or info button on each photo surface; (b) use only images that need no on-screen credit (owned by ROVA, licensed with attribution waived, CC0) on list surfaces; (c) obtain legal advice that a detail-page credit suffices. Option (b) avoids UI change and is possible for founder photos.

## 5. Missing photos and their effects

| Surface | Fallback | Evidence |
|---|---|---|
| Quiet Nearby | category postcard art chosen by category or name keyword, else "Photo unavailable" | `QuietNearbyScreen.kt:588-600`, `Postcard.kt:9-24` |
| Detail, related, map card | drawn landscape with an icon | `DestinationVisuals.kt:143-165` |
| Wishlist | "Photo unavailable" | `WishlistScreen.kt:226`; `core/designsystem/.../Surfaces.kt:61` |
| Explore hero | "Photo unavailable" or artwork | `ExploreScreen.kt:245-260` |

* Of the 54 wave-A candidates, 14 would get postcard art and 40 "Photo unavailable" in Quiet Nearby (SIMULATED from `Postcard.kt` rules and shortlist names and categories). Parks, malls, temples and museums have no art. Two assignments are wrong: "Church Street" (church art) and "Bugle Rock Park" (rocky coast).
* The Quiet Nearby hero prefers the first favourite with a credited photo (`QuietNearbyViewModel.kt:264-266`), so partial photo coverage changes which destination is featured. Publish photos for a whole cluster at once.
* For alternatives, `main` returns a bare `primary_photo_url`, so Android fetches destination details per alternative to get a credit (`QuietNearbyViewModel.kt:357-369`). `backend/perf-batch3` adds `primary_photo` with attribution (`crowds/quiet.py:103-118` on that branch); Android on `main` does not use it. API-volume owner: Agent H.

## 6. Caching, delivery and storage

| Topic | State | Evidence | Class |
|---|---|---|---|
| Loader | Coil 3.7.0 with the app's OkHttp client; crossfade | `app/.../RovaApplication.kt:35-50`; `gradle/libs.versions.toml:33` | STATICALLY VERIFIED |
| Memory cache | Coil default, about 20 % of the app's memory class | S1 | DOCUMENTED |
| Disk cache | Coil default: 2 % of free space, between 10 MB and 250 MB. Not configured by the app | S2 | DOCUMENTED |
| Cache headers | Coil 3 default strategy returns the disk copy and does not revalidate | S3 | DOCUMENTED |
| Offline | Cached list data (up to 7 days) plus whatever images are still in the disk cache. No image prefetch for offline packs | `feature/explore/ExploreScreen.kt` (`savedAtText`) | STATICALLY VERIFIED |
| Hosting | `destination_photos.url` is a free URL. Nothing uploads or serves editorial photos; media storage defaults to local disk, and S3 for media is not built | `core/config.py:172-187`; `docs/BLOCKERS.md:32` | STATICALLY VERIFIED |
| Thumbnails | The media service produces one JPEG, no thumbnail | `media/service.py:29-60` | STATICALLY VERIFIED |

Requirements:

1. Use immutable, versioned URLs. A withdrawn or re-licensed photo can otherwise persist on devices until evicted. After a takedown, also remove the row so no new client requests it.
2. Do not hotlink Wikimedia Commons from the app. Commons advises downloading for reuse (S5) and rejects non-standard thumbnail widths (S7). Host a copy with its credit.
3. Storage estimate, 3 photos per destination at about 0.7 MB per original plus thumbnail: wave A about 0.12 GB, waves A and B (113) about 0.24 GB, all 184 about 0.4 GB. ESTIMATED. Object storage and transfer cost belongs to Agent H. No infrastructure was created.
4. First Quiet Nearby view loads about 6 images, about 1 to 2 MB at 1,280 px thumbnails. ESTIMATED; measure with real files.
