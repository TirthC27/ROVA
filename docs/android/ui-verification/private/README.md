# Private UI checks

The [owner rules](../../OWNER_UI.md) supersede older mockup labels. These comparisons show the approved board at left and the installed APK at right. They are not pixel-match certifications.

API 36 emulator, 720 × 1600, 300 dpi and 420 dpi. Private demo debug build SHA-256 94ce6949253b609224348038d3f5ee3fa2d6d625ec91a26addf34d659cafa062 matched the installed package. The first launch during Android user unlock failed in WorkManager. The subsequent checks ran after Android finished unlocking. Two display copy tests passed. No backend or seed edits were made for this correction.

| Check | Observed result and remaining differences |
|---|---|
| [Sign-in](auth-comparison.png) | Full-bleed sunset. The Google action opens the private account picker. Font rendering and artwork reconstruction differ. Terms and Privacy have no configured target URLs. |
| [Explore](explore-comparison.png) | Seeded Plus account hero and three feature entries. The swipe left the cards in place. The header, search and omitted subtitle follow owner revisions. Local Awareness lacks the board's decorative background. |
| [Quiet Nearby](quiet-comparison.png) | Hero, distance, actions, alternative and horizontal favourites visible. Vertical swipe left the screen unchanged. Crowd badge opened alerts. The reference background and chart differ. No invented crowd level or missing destination photo was supplied. |
| [Offline](offline-comparison.png) | Shared header present. Empty-state illustration, controls and background differ. |
| [Community](community-comparison.png) | Seeded review and engagement counts visible. Card styling and inner-page navigation differ. |
| [Profile](profile.png) and [notifications](notifications.png) | Seeded name, active Plus status and notification body displayed without environment annotations. |
| [Compact Explore](smallexplore.png) and [compact Quiet Nearby](smallquiet.png) | Titles and controls fit at 420 dpi. Compact variants shorten the action rows and omit reward explanations. |

Keep the APK private. It uses the existing isolated backend through localhost port 8000. The emulator owner account was restored after testing. No purchase or reset of the backend was performed.
