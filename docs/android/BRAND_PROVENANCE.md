# Brand master provenance

Owner: Kiro Local, Lane B (`core/brand`). Required by `ROVA_UI/ROVA Logo/ROVA_LOGO_AND_BRAND_ASSET_RULES.md` §9 step 8: record the file name, version and source of every finalized master before release.

**Current state (2026-12-17): every entry is PENDING.** No owner-approved vector master is in the repository (docs/BLOCKERS.md A-BRAND-01). The app renders labelled "BRAND ASSET PENDING" placeholders, and `:core:brand:verifyBrandAssets` fails every release build (ADR-A104). Debug builds are not affected.

Status values: `PENDING` (master not supplied), `IMPORTED` (in the repository, owner sign-off outstanding), `APPROVED` (owner signed off the asset comparison).

## Masters

| Asset | Required source | File and version | SHA-256 | Imported into | Approved by / date | Status |
|---|---|---|---|---|---|---|
| Symbol (the angular ROVA symbol selected in the logo exploration) | Owner-approved original vector (SVG or equivalent) | — | — | `android/core/brand/src/main/kotlin/com/rova/core/brand/RovaBrandPaths.kt` (`symbol`) | — | PENDING |
| Wordmark (custom lettering, wordmark exploration option 10) | Owner-approved original vector | — | — | `RovaBrandPaths.kt` (`wordmark`) | — | PENDING |
| Horizontal lockup spacing and alignment | Approved lockup master or specification | — | — | `RovaBrandPaths.kt` (`lockupGapRatio`, `lockupWordmarkHeightRatio`); interim values are in use | — | PENDING |
| Minimum clear space | Master specification (brand rules §7 starting point: ¼ of the symbol height, interim) | — | — | `RovaBrandPaths.kt` (`clearSpaceRatio`) | — | PENDING |
| Premium lockup | Composed from the canonical lockup plus a separate "Plus" text label; no separate master exists or may be invented | n/a (composition) | n/a | `RovaPlusLockup` | — | PENDING (depends on symbol and wordmark) |
| Reversed / monochrome treatment | Same geometry in one colour (brand rules §4); colour from theme tokens | n/a (treatment) | n/a | `RovaBrandTreatment.Reversed` | — | PENDING (depends on symbol and wordmark) |
| Launcher / adaptive icon (foreground, monochrome) | Icon derived from the approved symbol with approved background and safe area | — | — | `android/app/src/main/res/` (Lane A); the placeholder `drawable/ic_launcher_placeholder_foreground.xml` must be removed | — | PENDING |
| Notification icon and app shortcuts | Derived from the approved symbol | — | — | `android/app/src/main/res/` (Lane A) | — | PENDING |
| Splash | Canonical symbol (no stacked lockup is approved) | — | — | `RovaBrandMark` and the splash resources (Lane A/E) | — | PENDING |
| Play Store and website assets | Same approved vectors | — | — | not in this repository | — | PENDING |

## Files that are NOT masters

These exist in `ROVA_UI/` (read-only) and must never be traced, typed over or imported as brand geometry:

| File | What it is |
|---|---|
| `ROVA_UI/ROVA Logo/ROVA Brand Preview.png` | Raster preview. Visual reference only |
| Every screen mockup in `ROVA_UI/` | Layout references. Their logos ("Rove", dot-matrix "R", angular "M", spaced "R O V A", "ROVA PLUS+") are generation artefacts (brand rules §1) |
| "ROVA logo and typography exploration.png", "Ten custom ROVA travel wordmarks.png", "ROVA trail-integrated wordmark exploration.png" | Exploration boards named in the brand rules; not in this repository and not substitutes for vector masters |

## Import checklist

1. Receive the original vector files from the owner. Record each file name, version and SHA-256 above.
2. Replace `RovaBrandPaths.kt` as described in its KDoc: viewport and path data copied verbatim, no placeholder marker.
3. Replace the launcher placeholder in `:app` with an icon derived from the symbol (Lane A).
4. Set `approved=true`, `approvedBy`, `approvedOn` and `source` in `android/core/brand/brand-masters.properties`.
5. Run `./scripts/gw.ps1 :core:brand:verifyBrandAssets` (must pass), then `:core:brand:recordRoborazziDebug` and review the new goldens in Beach/Mountain × light/dark.
6. Owner signs off the asset comparison (brand rules §10); change the statuses here to APPROVED.
