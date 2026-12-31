# Content dependency matrix (Agent F)

Snapshot `21b66d1`. "Minimum useful" is the least content that avoids an empty or broken-looking section; "recommended" is a sizing proposal for Workflow 2 derived from the page and card sizes in `SEEDING_READINESS_AUDIT.md` section 5. Recommended figures are estimates, not measurements. All figures are **per launch area** (a place with a boundary, such as a Goa district); the launch areas are not yet named (FINDING-3002).

## 1. Content dependencies (DEP IDs)

State is for a freshly deployed live database, then after the catalogue baseline is restored. "Seedable" says whether Workflow 2 may create it.

| ID | Dependency | Fresh live DB | After catalogue restore | Seedable | Source and licence | Findings |
|---|---|---|---|---|---|---|
| DEP-3000 | Destination catalogue (destinations, places, OSM refs) | Missing | Present (1,199,311 venues, 14 countries) | Yes, by existing import | OSM, ODbL 1.0 | 1518 |
| DEP-3001 | Timezone areas | Missing | Present (71,538 parts) | Yes, by existing import | timezone-boundary-builder, ODbL | 1518 |
| DEP-3002 | Licensed destination photos | Missing | **Missing (0)** | Yes, editorial import | Wikimedia Commons, per-file free licence; or ROVA-owned | 3000, 1505 |
| DEP-3003 | Destination descriptions | Missing | **Missing (OSM has none)** | Yes, editorial import | Wikidata CC0; or ROVA-authored | 3000 |
| DEP-3004 | Opening hours | Missing | Sparse; parsed OSM values labelled verified | Only from a named source | OSM (unverified); owner-checked | 1006 |
| DEP-3005 | Current crowd data | Missing | Missing | **Never** | Authorized sources, BestTime (paid), contributors | 1002 |
| DEP-3006 | Crowd prediction history (6 weeks) | Missing | Missing | **Never** | Contributor observations | 2001, 1003 |
| DEP-3007 | Community favourites signal (≥3 distinct users) | Missing | Missing | **Never** | Real users | 3001 |
| DEP-3008 | Local Awareness tips | Missing | Missing | Only as labelled editorial after schema prerequisites | Real users; ROVA editorial | 1503 |
| DEP-3009 | Community footprints | Missing | Missing | **Never** as verified visits | Real users | 1503 |
| DEP-3010 | Community summaries (≥3 users) | Missing | Missing | **Never** | Derived from real footprints | 3001 |
| DEP-3011 | Offline map regions and packages | Missing | Missing | Yes, operator build | Protomaps (ODbL produced work), Mapterhorn/Copernicus | 3003 |
| DEP-3012 | Contributor and editorial profiles | Not representable | Not representable | Needs new scope | n/a | 1502, 1015, 2008 |
| DEP-3013 | Help topic answers | Missing (7 raw topic codes, no answers) | Missing | Yes, editorial text | ROVA | 2013 |
| DEP-3014 | Published creator programme terms | Missing (`terms_version` NULL) | Missing | Yes, admin action after legal approval | ROVA legal | 1024 |
| DEP-3015 | Reward items beyond Plus | Disabled (bag, book, hotel stock 0) | Same | Product decision | ROVA | none |
| DEP-3016 | Published Terms, Privacy policy, consent policy version | Missing (`pending-b13`) | Missing | Yes, legal content | ROVA legal | 502, 503 |
| DEP-3017 | Hidden Gems curation | Deferred | Deferred | Deferred (excluded) | ROVA editorial | none (section 31.1) |
| DEP-3018 | Plans catalogue | Present (3 rows, migration) | Present | n/a | Migration data | none |
| DEP-3019 | Destination (41) and Local Awareness (3) categories | Present (migration) | Present | n/a | Migration data | none |
| DEP-3020 | Related destinations | Derived | Present (up to 6 within 25 km) | n/a | Derived | none |

**Counts.** 21 dependencies. 2 are present after migration (DEP-3018, 3019), 1 is derived once the catalogue exists (DEP-3020), 1 is deferred (DEP-3017). **17 are missing on a freshly deployed live database** (DEP-3000 to DEP-3016). Restoring the catalogue resolves 2 of them (DEP-3000, 3001), leaving **15 missing**. Of those 15, 5 must come from real use or providers and must never be seeded (DEP-3005, 3006, 3007, 3009, 3010), 1 is not representable without new scope (DEP-3012), and 9 can be produced as clearly identified editorial, legal or operator content (DEP-3002, 3003, 3004, 3008, 3011, 3013, 3014, 3015, 3016).

## 2. Matrix per app section

| Section (FEAT) | Required entities | Minimum useful | Recommended initial | Geographic distribution | Images | DB / backend / storage / moderation prerequisites | Source and licensing | Empty-state requirement |
|---|---|---|---|---|---|---|---|---|
| Start, onboarding, sign-in, setup (001-004) | Static art; legal docs | Terms and Privacy published | Same | n/a | Bundled art | DEP-3016; FINDING-502/503 | ROVA | n/a |
| Explore (005) | Destinations (server only); Hidden Gems hero; 3 static cards | Catalogue within 25 km | Catalogue | Every launch area | Hero is artwork for free users | Destination sections are not rendered (FINDING-510, integration) | OSM | Area-required state exists (`ExploreScreen.kt:131-141`) |
| Quiet Nearby (006) | Destinations, photos, favourites, crowd | One place within 15 km | Hero fallback decision; credited photos for the nearest destinations | Every launch area | Credited photo per shown place (card shows "photo unavailable" otherwise) | FINDING-3001 hero fallback; crowd source (FINDING-1002) | OSM, Commons | Hero absent and "unverified" labelling (TEST-3002) |
| Crowd insights and predictions (006, 2018) | Crowd conditions, history | None can be seeded | Enable an authorized or budgeted source | Every launch area | n/a | FINDING-1002, 1003, 2001 | Provider terms | "Unavailable" never shown as low (A, B verified) |
| Destination detail and map (012) | Destination, photos, description, hours, related, summary | Name, category, location | Description and ≥1 credited photo for each destination likely to be opened | Every launch area | `thumbnail_url` for cards, `url` for hero pager; width/height | FINDING-3000; 527 (original-size hero) | Commons per-file licence; Wikidata CC0 | Photo unavailable, hours unknown, summary hidden |
| Search (008) | Places, destinations | Catalogue | Catalogue; alternative names searchable (FINDING-1517) | Launch countries | none | none for seeding | OSM | No-results state for outside coverage (TEST-3006) |
| Offline maps (007) | Map regions, published packages, style | One package per launch area | 2D package per launch area; terrain only if sold | Every launch area | n/a | Package build and storage (FINDING-3003) | Protomaps, Mapterhorn credit | Empty region list (TEST-3000) |
| Local Awareness (009) | Tips, categories, authors | 1 current tip per area | 5 current tips per area covering transport, expenses and food (free view shows 5) | Every launch area | Optional photo or sticker | Only if editorial: B0-4 to B0-6 (provenance, validity rule, seed command); otherwise real users only | ROVA editorial, labelled | Empty feed (TEST-3000) |
| Community Footprints (010) | Verified footprints | Real users only | None seeded | n/a | Approved user photos | FINDING-1501 photo removal; 539 report control | Real users | Empty feed; "be the first" copy |
| Points wallet and rewards (010, 2017) | Own ledger; reward catalogue | Plus reward enabled | Product decision on other rewards | n/a | Reward images bundled | DEP-3015 | ROVA | Zero balance |
| Hidden Gems (011, deferred) | `is_hidden_gem` | Deferred | Deferred | n/a | Credited photo | Deferred | ROVA editorial | Locked/empty states exist |
| Profile (014) | Own account | Display name | n/a | n/a | No profile photo exists | FINDING-1502 if profiles enter scope | n/a | n/a |
| Wishlist (015) | Own saves | n/a | n/a (never seed) | n/a | Destination photo | Requires DEP-3002 for card images | n/a | Empty saved list |
| Notifications (016) | System-generated | n/a | n/a | n/a | n/a | Push not implemented (FINDING-505) | n/a | Empty inbox |
| Settings, privacy, help (017, 018) | Legal docs, help topics | Legal docs | Help answers for 7 topics | n/a | n/a | DEP-3013, 3016 | ROVA | n/a |
| Plus, subscription (019, 020) | Plans, Play products | Plans (present) | Play product mapping | Markets IN and INTL | n/a | FINDING-507 (billing) | ROVA | n/a |
| Creator programme (021) | Terms | Published terms | Same | n/a | n/a | DEP-3014 | ROVA legal | Closed state |
