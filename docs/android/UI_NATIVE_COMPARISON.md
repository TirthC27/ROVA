# ROVA native UI comparison, 18 December 2026

No screen has passed pixel verification. The earlier fidelity report covers a different build.

[Demo APK](../../android/build/outputs/ROVA-ui-review.apk) SHA-256 68f1de7f0b4497ff36ee3a16abd7163517e7c29407e04e84f754e803f05d34ef. The installed package matched this digest. API 36 emulator, 400 dpi, default text size. Full captures include system bars and the demo strip. Widths match the originals at 1× for sign-in and 2× for onboarding. The extra height allows for system and demo chrome.

| Capture | Remaining visual differences |
|---|---|
| [Sign-in](ui-verification/screenshots/signin-check.png) | The generated sunset differs in reconstructed leaf and sand details. The native headline and Google button sit higher than intended. The glyphs, button fill and legal spacing differ. The demo build adds an account selector. The existing legal labels have no configured targets. |
| [Quiet Nearby](ui-verification/screenshots/intro-1-check.png) | Heading weight and letterforms differ. The illustration is slightly higher. The arrow and dots have flat fills. |
| [Discovery](ui-verification/screenshots/intro-2-check.png) | Heading size and baseline differ. The original illustration scales inside a common art area. The wordmark uses the first board's inset. |
| [Offline](ui-verification/screenshots/intro-3-check.png) | Heading letter spacing, body baseline, wordmark inset and arrow geometry differ. |
| Name setup | Original tag artwork added. Field, ornaments and keyboard layout still need a capture. |
| Permissions | Original coastline artwork added. The palm crown is cropped. Rows and footer need a capture. |
| Theme setup | Generated beach and mountain illustrations omit the selectors so native selection remains visible. Texture and crop differ. Card geometry needs a capture. |
| Shared branding | Raster exports from the supplied brand preview stand in for missing vector masters. Scaling, tint and lockup spacing need verification. |

The other 33 PNGs have no new screen-specific implementation or comparison in this pass. No genuine destination photos were generated. No payment, real Google login or full backend regression test was performed.
