# ROVA screen measurements

The approved artwork remains in ROVA_UI. Approximate extents below exclude phone frames. Ratios use the visible card width, except where the denominator is named. Heights contract on short screens. They are visual checks, not pixel-match claims.

| Screen | Approved bounds measured on reduced boards | Implementation and remaining differences |
| --- | --- | --- |
| Explore | Hero 129 × 87, action grid 129 × 94, left column about 49% | Width caps 0.67 and 0.73, two equal columns and a short gap. Search and canonical header follow the owner revision. The private locked view protects the destination. |
| Offline library, empty | Panel 193 × 132, search 191 × 24 | Panel ratio 1.46. Button opens region selection. Folded map cutout and contours differ. |
| Offline search | Three results share a curved panel, rows about 28 px tall at 202 px width | Native query, clear action, real names and sizes. No placeholder map. |
| Select area | Map occupies most of the 202 × 360 viewport | Real boundaries and tiles plus a separate action panel. The side control, contour mask and 3D switch differ. |
| Download | Circular meter about 48 px across at 202 px width | 88 dp meter. Uses real transfer activity. An offshore tile is outside the available coverage. |
| Downloaded | Card 195 × 97, left image about 40% | Two native map previews. Credits take extra room. |
| Awareness | Wide photograph about 140 × 91 plus caption band | 1.54 photo ratio. Matching photo and compact credit on the ticket. Some text-only reports have no licensed photo. |
| Hidden Gems | Front photo about 147 × 218 at 166 px screen width | Width inset 14 dp. Native drag and buttons retained. Contributor and score overlays lack data. |
| Details | Main photo about 132 × 72 | 1.84 ratio, native gauge and covered-area preview. Current actions, related content and source credit remain available. |
| Profile and Settings | Banner 156 × 65, theme cards around 46% of panel width | Native stats and fixed profile menu. Settings retains a list for additional account and privacy actions. |
| Plus | Results about 80% of phone width, centered | Native state dialogs. Success and failure were rendered in isolation on a scrim, without billing. |
| Creator | Artwork about 149 × 102, two benefit rows | Capped art height, shared icons and the existing terms and eligibility checks. Referral history lacks the approved activity drill-down. |

The gallery contains normal app flows and labeled isolated states from incremental builds in this pass. Screen time, fonts, avatar initials, source imagery, system chrome, map coverage and exact insets vary. The original wallet and external navigation are intentionally retained. Earlier evidence for unchanged screens remains in the prior review.

