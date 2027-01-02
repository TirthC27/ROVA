# Content sourcing strategy

Agent G. Not legal advice. Publicly visible photos are not free to reuse, and no scraping is proposed. Nothing was downloaded for the catalogue and no rights holder was contacted.

## 1. Photo sources, in order of preference

| Source | Licence position | Cost | Fit | Conditions and limits |
|---|---|---|---|---|
| Founder or ROVA-commissioned photos | ROVA owns or holds a written licence | Travel time | Best for wave A: 54 places in two cities | Keep the original file and date as proof. For commissioned work, get a written assignment or licence. Venue rules in section 3 |
| Contributor photos under an explicit photo licence | Written grant per contributor | Low | Good for hill and coast clusters later | The app terms licence is not enough (section 4) |
| Official venue or tourism-body photos | Written permission naming ROVA, in-app display, resizing and cropping, duration | Usually free, slow | Museums, malls, parks with press offices | A press page is not a licence unless its terms say so. Store the permission reference in `source_ref` |
| Wikimedia Commons (CC0, public domain, CC BY, CC BY-SA) | Per-file licence | Free | Famous monuments | Verify each file's author and licence; Wikimedia gives no warranty (S5). Credit and licence link required for BY and BY-SA (S6). Host a copy; do not hotlink (S5, S7) |
| Existing authorised integration: Wikidata plus Commons job | Already approved by the owner for data (`docs/BLOCKERS.md:22`) | Free | Gives at most one photo per matched item | Disabled by default. **Do not run it on the loaded catalogue**: it creates duplicate records (`discovery/ingestion.py:282-320`). Its licence filter is at `ingestion.py:79` and `164-190` |

No other authorised photo integration exists. BestTime supplies no photos in ROVA's integration (`03-besttime/CACHING_AND_USAGE_RIGHTS.md` section 2). OSM provides no photos here. Do not store photos from any map or places provider unless its terms permit it; none is integrated.

Commons availability per shortlisted place was not queried. Coverage is unknown (UNAVAILABLE).

## 2. Descriptions and facts

* Write original descriptions of 1 to 3 sentences from checked facts: what the place is, why people go, and one practical point. Avoid volatile facts (price, hours, ratings, crowd claims) and superlatives without a source.
* Record the source for each fact (official site, government tourism page, on-site observation). Facts are not copyrightable; do not copy or closely paraphrase another site's wording.
* Wikidata descriptions are CC0 and short, but they are labels such as "fort in India", not destination copy. Wikipedia text is CC BY-SA and would carry attribution and share-alike; avoid it.
* Drafting with a language model is acceptable only if a person checks every factual statement before publication.
* Set `description_source_id` to a registered ROVA editorial data source (the admin API can register a source: `admin/router.py` `register_source`). The OSM upsert does not overwrite `description` (`venues/upsert.py:266-292`, STATICALLY VERIFIED), so reviewed text survives a refresh. It does overwrite `name`, `category` and location, so name and category corrections need an override.

## 3. Photography rules to check before shooting

| Setting | What the sources say | Action |
|---|---|---|
| Buildings, monuments and public sculpture | Section 52(1)(s) and (t) of the Copyright Act 1957 permit photographing works of architecture and permanently public sculptures (S9, secondary source) | Covers copyright only, not site rules, privacy or trademarks. Confirm murals and temporary art separately |
| ASI protected monuments (forts, caves such as Ajanta, Ellora, Elephanta) | Anyone may take photographs; camera stands and extra lights need written permission; filming needs a licence (S8). The Director-General may restrict a named monument (Rules 1959, rule 40, S10). ASI site museums have their own photography policy with a per-photograph commercial fee (S11, search excerpt only) | Handheld exteriors. Before commercial use, confirm with the ASI circle; secondary sources say commercial photography needs written permission, which the FAQ does not state |
| Malls, museums, galleries, zoos, theme parks | Private or managed property | Ask the operator in writing (HYPOTHESIS that many restrict commercial photography) |
| Religious sites | Local rules | Ask; do not photograph inside sanctums or worshippers |
| People | Privacy and personality rights apply regardless of licence (S5, S6) | No identifiable person as the subject; blur faces and number plates when prominent |

## 4. Contributor and footprint photos

The app terms (draft on `origin/android/initial:rova-landing/content/legal/terms.md:314-318`; not on `main`; the app is unreleased) grant ROVA a licence to use user content "within the service", only as needed to operate and improve ROVA, ending when the content is deleted. Shared footprints appear without a name, while `destination_photos.author` is mandatory.

Recommendation: do not promote footprint photos to destination photos under that licence. Use a separate opt-in grant that states destination-cover use, cropping, credit name, and what happens on withdrawal. Uploaded photos are also held private until moderation and footprint photos of people are likely (HYPOTHESIS).

## 5. Work order and effort (wave A)

1. Resolve the 16 geographic items in the CSV (duplicates, sub-features, 3 missing streets).
2. Agree the display names (3 Devanagari or mixed-script names).
3. Register data sources "ROVA photography" (kind `photos`) and "ROVA editorial" (kinds `destinations`, `hours`) at implementation time.
4. Shoot by cluster so a whole Quiet Nearby area gets photos together: South Mumbai, Bandra–Juhu, Central Bengaluru, Lalbagh–Jayanagar.
5. Write and fact-check descriptions; record hours evidence during the visit (`OPENING_HOURS_AUDIT.md` section 6).
6. Fill gaps from Commons, then venue permissions.

Effort: `02-geography/LAUNCH_SCENARIOS.md` section 3 assumes 0.5 to 2 hours per destination (27 to 108 hours for wave A). On-site photography of 3 images with travel is likely at the upper end or above it (HYPOTHESIS). Measure the first 10.

Loading needs a script or an admin endpoint. That is implementation work and was not done.

## 6. External sources

Accessed 2026-12-31. Content was rephrased for compliance with licensing restrictions.

| Id | Title | Publisher | URL | Claim used | Limitations |
|---|---|---|---|---|---|
| S1 | Image Loaders | Coil | https://coil-kt.github.io/coil/image_loaders/ | Default memory cache share; disk cache configurable | Current docs, not pinned to 3.7.0 |
| S2 | `DiskCache.kt` | coil-kt on GitHub | https://raw.githubusercontent.com/coil-kt/coil/main/coil-core/src/commonMain/kotlin/coil3/disk/DiskCache.kt | Disk defaults 2 %, 10 MB to 250 MB | `main` branch, may differ from 3.7.0 |
| S3 | `CacheStrategy.DEFAULT` | Coil API docs | https://coil-kt.github.io/coil/api/coil-network-core/coil3.network/-cache-strategy/-companion/-d-e-f-a-u-l-t.html | Default returns the disk response | Same version caveat |
| S4 | Reducing image download sizes | Google, Android Developers | https://developer.android.com/topic/performance/network-xfer | WebP and AVIF support and savings | General guidance |
| S5 | Commons: Reusing content outside Wikimedia | Wikimedia Commons | https://commons.wikimedia.org/wiki/Commons:Reusing_content_outside_Wikimedia | Attribution, licence link, no warranty, hotlinking not recommended | Community guidance; the file's licence governs |
| S6 | Deed, Attribution-ShareAlike 4.0 | Creative Commons | https://creativecommons.org/licenses/by-sa/4.0/ | Credit, licence link, indicate changes, share-alike for adaptations | A summary; the legal code governs; other versions differ |
| S7 | Common thumbnail sizes | MediaWiki | https://www.mediawiki.org/wiki/Common_thumbnail_sizes | Standard widths include 960 and 1,280; non-standard hotlinks are rejected | May change |
| S8 | FAQ | Archaeological Survey of India | https://asi.nic.in/HQ/faq/ | Photography allowed; stands and lights need permission; filming licensed | FAQ, undated; says nothing explicit about commercial stills |
| S9 | Freedom of panorama in India | Selvam & Selvam (law firm) | https://selvams.com/insights/freedom-of-panorama/ | Section 52(1)(s) to (u) | Secondary. Official texts not reached: indiankanoon.org returned 403, copyright.gov.in failed TLS verification |
| S10 | Ancient Monuments and Archaeological Sites and Remains Rules, 1959 (rules 40 and 41) | Indian Kanoon copy; official PDF at culture.gov.in | https://indiankanoon.org/doc/87926656/ | DG may restrict copying (including photography) of a named monument | Read from search excerpts only; PDF not readable by the fetch tool |
| S11 | Photography/Filming policy for ASI Archaeological Site Museums | ASI (copy on delhitourism.gov.in) | https://www.delhitourism.gov.in/dt/efilm/tnc/ASI/asitnc.pdf | Commercial per-photograph fee for site museum photographs | Search excerpt only; fee and currency of policy unconfirmed |
| S12 | Attribution Guidelines | OpenStreetMap Foundation | https://osmfoundation.org/wiki/Licence/Attribution_Guidelines | Visible "OpenStreetMap" credit with licence access; search results and apps must credit | Safe-harbour guidance; ODbL text governs |
