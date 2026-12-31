# ROVA-OpenData: export preview for the founder

**Status 2026-12-25: nothing is published.** This file shows what the first public release of ROVA-OpenData would
contain if it were published from today's development catalogue. The export was produced and validated locally
(outside the git repository, in `/projects/sandbox/ROVA-OpenData-export/`); no GitHub repository, release or
upload exists. Background: [OSM_LICENSING.md](OSM_LICENSING.md) (why ROVA must offer this database under the
ODbL) and [OPEN_DATA_EXPORT.md](OPEN_DATA_EXPORT.md) (how to run the export). Blocker: B-31.

**Update 2026-12-25 19:46 UTC (rules v5).** The export was regenerated after the `heritage=2` corrections
([HERITAGE2_AUDIT.md](HERITAGE2_AUDIT.md)): rules v4 (181 venues inactive, 2 reclassified) and the v5 curated review
(10 verified public sites restored, 16 unsuitable venues inactive, 2 primary-object corrections). Totals:
1,199,680 venues (1,199,216 active, 464 inactive), 176,142 places, 31 data files. Validator: **ok, 0 failed checks**,
counts equal to the database for all 14 countries (151 s). Reproducibility: FR, GB and SG exported a second time,
all 6 data files and the 4 documents byte-identical. Earlier exports (rules v3 16:34 UTC, rules v4 18:48 UTC) were
deleted after this check; their `manifest.json` and `SHA256SUMS` are kept in [open_data_history/](open_data_history/).
§ 1 shows the current files; §§ 5–7 describe the first validation. Repository URL
`https://github.com/TirthC27/ROVA-OpenData`; the contact e-mail is still a placeholder.

## In short

| | |
|---|---|
| Content | 1,199,680 venues (1,199,216 active, 464 inactive) and 176,142 administrative places, 14 countries |
| Format | GeoJSON Lines, gzip, one file per country and kind; US and Canada venues split into 90 MiB parts |
| Release size | 37 release assets, 972,135,632 bytes (927.1 MiB); data files 972,075,959 bytes; largest file 94,299,646 bytes (89.93 MiB) |
| Repository size | 8 documents, 46,905 bytes, plus `manifest.json` (16,143 bytes) per release. No data in git |
| Licence | ODbL 1.0 (official text, SHA-256 pinned); contents DbCL 1.0; © OpenStreetMap contributors |
| Validation | `backend/scripts/ci/open_data_validate.py`: every check passed, counts equal the database (below) |
| Needs before publishing | Founder approval and the official public contact e-mail (§ 9). GitHub owner decided: `TirthC27` |

## 1. What would be published

### 1.1 Git repository `ROVA-OpenData` (documents only)

Staged at `/projects/sandbox/ROVA-OpenData/`. `README.md`, `LICENSE`, `ATTRIBUTION.md` and `SCHEMA.md` are
byte-identical to the copies the export wrote into the release.

```
ROVA-OpenData/
  .gitignore          156 B  975a334866f27124b59ed09e6cc27b2467d5e8e1cf9dc94a58696fad787ecce1  (blocks *.gz and data/*)
  ATTRIBUTION.md    1,799 B  7ac329d1748f86551f8791ac81e7575bd2f3e8d12139e9d700979591c788d6b8
  CHANGELOG.md        754 B  957936531162355d08ce4e2eaf290b7525fd6fa4a92922e08a42f55ab31d8ae2
  LICENSE          26,324 B  2567c5c46ac676f566bee875f6b192269a6f339583eb617fe3473af72f5e0c45
  PUBLISHING.md     5,676 B  1f9d5d80f44227eac0d77b02e3f233032df908e690e8278679453a2bca1b75bb
  README.md         4,213 B  cbf20fec9fee31d738932433a388ac5040410384a23480ff0bab9c92db15ddc0
  SCHEMA.md         7,218 B  864b83d26e121de9166b6a270af20957894848f538d536038ab34c738e2c3ae0
  data/README.md      772 B  3b2f81701c3c9fdc1e969fb8b6a1640e0bfe18465434d6554a34c67dd0ac0273
  manifest.json    16,954 B  (copied from the release at publication; the hash changes with every export)
```

`README.md` contains the repository URL `https://github.com/TirthC27/ROVA-OpenData` (owner decided) and still
the placeholder `<CONTACT EMAIL: to be provided by the ROVA founder before publication>`. Adding the contact
changes the hash of `README.md` only.

### 1.2 Release assets (GitHub release `vYYYY.MM.DD`)

Release asset names are the export paths with `/` replaced by `-`. Hashes and sizes are those of the validated
export (exported 2026-12-25 19:46 UTC, after the rules v5 curated review). `manifest.json` and `SHA256SUMS` contain the export time, so their hashes
change on every run; every other file is byte-identical for an unchanged database.

| Release asset | Features | Bytes | MiB | sha256 |
|---|---:|---:|---:|---|
| `places-AE.geojsonl.gz` | 382 | 198,755 | 0.19 | `c00803869d34e1b937b184e0ed217cd98ec3fd7f88089364a46abb795f438882` |
| `places-AU.geojsonl.gz` | 16,269 | 28,649,004 | 27.32 | `75c9f554172993e16485d0cec5c52cd15c8fd4defd4b023fede3a044d1242b5a` |
| `places-CA.geojsonl.gz` | 7,148 | 17,623,699 | 16.81 | `b824dc7ba3736606f7b7affe42fc3c161e290c32087d4c3c186ba1fb9a525297` |
| `places-DE.geojsonl.gz` | 11,246 | 26,058,690 | 24.85 | `d41a02bc85eacc8795ae3cede07e573ebbbda2d7125f28c90ee8ab0b0970daf1` |
| `places-ES.geojsonl.gz` | 8,237 | 15,733,500 | 15.00 | `dd8e894bfc731c77c5a37b9262e7c21b317e3294d551980e585bfdac45142d69` |
| `places-FR.geojsonl.gz` | 34,857 | 52,585,348 | 50.15 | `4ef05a355db7ad3673a172ce1b44afce321bd7dd94d43737a0406738a1666694` |
| `places-GB.geojsonl.gz` | 376 | 6,407,134 | 6.11 | `ae62f631aefbc21f90793131cae550a20770d8dbaf7996599b3f8fa699c19dfc` |
| `places-IN.geojsonl.gz` | 58,319 | 42,565,637 | 40.59 | `baaa0c8aa3c2aa6da0e8b68c80a17fa9686960f3483ff3bdf83cccea75e09463` |
| `places-IT.geojsonl.gz` | 8,024 | 18,045,705 | 17.21 | `027a6c6a80194f96686dd12b47a31a8626e6f45aceddbfb4d41473af78e5b4cf` |
| `places-MY.geojsonl.gz` | 199 | 1,522,778 | 1.45 | `0b9526aa0361ed6f284e2ca5cd62907da0246a03da23c7acbef1b23b21b1010c` |
| `places-NL.geojsonl.gz` | 354 | 692,898 | 0.66 | `98d3a4bef2a07f362af9f0c133d337d90e74c75f35d5d1f09b56d7451349400e` |
| `places-PH.geojsonl.gz` | 960 | 2,467,924 | 2.35 | `2a9d1fe8a8012a35ee1c60ac8fed954d2025b5e33fc48fc9cf53c491bb90a049` |
| `places-SG.geojsonl.gz` | 56 | 47,623 | 0.05 | `77c7653b25ca11003958dd27b7d10f5999c234680a57fae9c9b5b81cd8871f2c` |
| `places-US.geojsonl.gz` | 29,715 | 34,212,935 | 32.63 | `1e1b5246da687df60971332f993359afa6cf81328d55c692774b0f9195669771` |
| `venues-AE.geojsonl.gz` | 2,065 | 803,390 | 0.77 | `3da8bec6dad65388909f7b93624b81681f465a7a11ffc0fa1d767e778cd4623b` |
| `venues-AU.geojsonl.gz` | 68,661 | 55,721,374 | 53.14 | `38719ada83cb2acb76b6045c53d5b097318cce13e859a7fa18fa007b8de6d892` |
| `venues-CA-part-0001.geojsonl.gz` | 41,041 | 94,205,451 | 89.84 | `3e50ef6144be418e3e8e510b7d7c1a1ad749df232857f81d80bc4c5e25382a40` |
| `venues-CA-part-0002.geojsonl.gz` | 32,711 | 80,694,124 | 76.96 | `34ff9daaaa37df628c299705f70e590c6f1901388e7a0ded29e672375b9d5fb2` |
| `venues-DE.geojsonl.gz` | 171,174 | 58,976,620 | 56.24 | `a3362de2e33062a7359f86a8818a72e63350a0e010437aa21467322ad722a28a` |
| `venues-ES.geojsonl.gz` | 99,129 | 37,445,445 | 35.71 | `db36f6f9b785e85020716ffb15de8785a644195df94009b453196d0cf924f19d` |
| `venues-FR.geojsonl.gz` | 149,672 | 48,468,224 | 46.22 | `57cd74161a636879b43a561f91c4a3328643dfeb57c28e1f826098cb699cbf62` |
| `venues-GB.geojsonl.gz` | 83,981 | 37,761,805 | 36.01 | `6a1a30dca23d29b9e9fc0a8ebe9583ef7e1acc9ec3697073547c20f12b312a42` |
| `venues-IN.geojsonl.gz` | 34,592 | 12,163,691 | 11.60 | `f3ed599d987391404cf3ccb260ddec60a26b2e88442c3fdb783cf2d6bbe86dac` |
| `venues-IT.geojsonl.gz` | 115,270 | 38,239,314 | 36.47 | `50ddaeb17b52bd1b27e350127ee56b71834cceed10553005038036b3ff8af715` |
| `venues-MY.geojsonl.gz` | 8,643 | 7,481,201 | 7.13 | `47c73d60e7690fc7fc022dbb731090f5c0451531fb0b94a95cb5b43c3228d004` |
| `venues-NL.geojsonl.gz` | 18,671 | 12,109,485 | 11.55 | `5b38ad2a18f525b3136567b172f77e99780f2f365172872b3148c7337e97e2f3` |
| `venues-PH.geojsonl.gz` | 13,082 | 8,856,475 | 8.45 | `3c3a0fa70c5950937176cb0f5ca2943386a446cc076a8d6bb5313fa8ff237117` |
| `venues-SG.geojsonl.gz` | 1,974 | 685,626 | 0.65 | `8f6845c54236035f2bce9826ebd92fa624ec6d1d962c93b9023c399fead1539f` |
| `venues-US-part-0001.geojsonl.gz` | 147,657 | 94,299,646 | 89.93 | `4b8efdb3c9cfb5370d2e4a0baf07fa9088a7103a9ca016a3b4874559cbadf936` |
| `venues-US-part-0002.geojsonl.gz` | 146,823 | 93,873,903 | 89.53 | `71aec3e2f15585712eef60fa93098ff6fbf1df408ca5f78961cc877b1fe2e7f6` |
| `venues-US-part-0003.geojsonl.gz` | 64,534 | 43,478,555 | 41.46 | `1dbfbc107bb8344bbf2cee95fdf0071005487b4a1fa8dbe5e2b80e9e27857db0` |
| `manifest.json` | – | 16,954 | 0.02 | `853f5adbd94e2c956045bec306418dcaf6700278c55d9f74e82f3f6144e940bf` |
| `SHA256SUMS` | – | 3,165 | 0.00 | `a1d94228d241678fc5932e03c69b731a978d46bfeb6410ece86c0d559a1c3a41` |
| `LICENSE` | – | 26,324 | 0.03 | `2567c5c46ac676f566bee875f6b192269a6f339583eb617fe3473af72f5e0c45` |
| `ATTRIBUTION.md` | – | 1,799 | 0.00 | `7ac329d1748f86551f8791ac81e7575bd2f3e8d12139e9d700979591c788d6b8` |
| `README.md` | – | 4,213 | 0.00 | `cbf20fec9fee31d738932433a388ac5040410384a23480ff0bab9c92db15ddc0` |
| `SCHEMA.md` | – | 7,218 | 0.01 | `864b83d26e121de9166b6a270af20957894848f538d536038ab34c738e2c3ae0` |

`venues-*` files hold the venues, `places-*` files the administrative areas (country, states, districts, cities,
areas). Users verify downloads with `sha256sum -c SHA256SUMS --ignore-missing`.

### 1.3 Per country

| Country | Venues | Active | Inactive | Venue files | Venue MiB | Places | Place MiB |
|---|---:|---:|---:|---:|---:|---:|---:|
| AE | 2,065 | 2,064 | 1 | 1 | 0.8 | 382 | 0.2 |
| AU | 68,661 | 68,660 | 1 | 1 | 53.1 | 16,269 | 27.3 |
| CA | 73,752 | 73,752 | 0 | 2 | 166.8 | 7,148 | 16.8 |
| DE | 171,174 | 171,169 | 5 | 1 | 56.2 | 11,246 | 24.9 |
| ES | 99,129 | 99,115 | 14 | 1 | 35.7 | 8,237 | 15.0 |
| FR | 149,672 | 149,635 | 37 | 1 | 46.2 | 34,857 | 50.1 |
| GB | 83,981 | 83,896 | 85 | 1 | 36.0 | 376 | 6.1 |
| IN | 34,592 | 34,454 | 138 | 1 | 11.6 | 58,319 | 40.6 |
| IT | 115,270 | 115,267 | 3 | 1 | 36.5 | 8,024 | 17.2 |
| MY | 8,643 | 8,627 | 16 | 1 | 7.1 | 199 | 1.5 |
| NL | 18,671 | 18,669 | 2 | 1 | 11.5 | 354 | 0.7 |
| PH | 13,082 | 13,079 | 3 | 1 | 8.4 | 960 | 2.4 |
| SG | 1,974 | 1,967 | 7 | 1 | 0.7 | 56 | 0.0 |
| US | 359,014 | 358,862 | 152 | 3 | 220.9 | 29,715 | 32.6 |
| **Total** | **1,199,680** | 1,199,216 | 464 | 17 | 691.7 | **176,142** | 235.4 |

Feature counts are identical to the database rows that the export is defined to contain (validation, § 5).

## 2. Three sample features

Exactly as exported (one JSON object per line in the files; pretty-printed here), with ring coordinates truncated.
All three are from Singapore.

### 2.1 Mapped boundary: Foo Hai Ch'an Monastery, Singapore (way/46928504)

`boundary_type` mapped: a MultiPolygon with one ring of 7 positions (the first 3 and the closing position shown).

```json
{
  "type": "Feature",
  "id": "136148ae-cbe7-46f8-8e95-09902ebfa1b8",
  "geometry": {
    "type": "MultiPolygon",
    "coordinates": [
      [
        [[103.8880116, 1.3180527], [103.8884696, 1.3177134], [103.8888217, 1.3177804], "… 3 more positions …", [103.8880116, 1.3180527]]
      ]
    ]
  },
  "properties": {
    "rova_id": "136148ae-cbe7-46f8-8e95-09902ebfa1b8",
    "osm_type": "way",
    "osm_id": 46928504,
    "osm_version": 5,
    "osm_url": "https://www.openstreetmap.org/way/46928504",
    "osm_refs": [
      {"type": "way", "id": 46928504, "role": "primary"}
    ],
    "name": "Foo Hai Ch'an Monastery",
    "alt_names": [],
    "localized_names": {
      "en": "Foo Hai Ch'an Monastery",
      "zh": "福海禅寺"
    },
    "category": "religious_site",
    "subcategory": "temple",
    "country_code": "SG",
    "admin_region": "Geylang",
    "locality": "Singapore",
    "place_id": "ecff54be-7fa2-41ce-ad84-e3f6ee186578",
    "timezone": "Asia/Singapore",
    "rep_point": [103.888543, 1.3179166],
    "boundary_type": "mapped",
    "boundary_confidence": "high",
    "boundary_source_ref": "way/46928504",
    "boundary_flags": [],
    "boundary_area_m2": 4766.0,
    "boundary_updated_at": "2026-12-24T21:38:17Z",
    "website": "http://www.foohai.org/",
    "opening_hours_raw": "Mo-Sa 09:00-17:00; Su 09:00-16:00",
    "opening_hours": [
      {"day": 0, "open": "09:00", "close": "17:00"},
      {"day": 1, "open": "09:00", "close": "17:00"},
      {"day": 2, "open": "09:00", "close": "17:00"},
      {"day": 3, "open": "09:00", "close": "17:00"},
      {"day": 4, "open": "09:00", "close": "17:00"},
      {"day": 5, "open": "09:00", "close": "17:00"},
      {"day": 6, "open": "09:00", "close": "16:00"}
    ],
    "status": "active",
    "inactive_reason": null,
    "record_source": "openstreetmap",
    "record_source_ref": "way/46928504",
    "source_updated_at": "2023-09-22T07:20:11Z",
    "last_synced_at": "2026-12-25T10:40:28Z"
  }
}
```


### 2.2 Point-only venue: Sim Kwong Ho shophouses, Singapore (node/11818534979)

```json
{
  "type": "Feature",
  "id": "0095607c-aa9b-42dc-a19c-2b0a291b2596",
  "geometry": {
    "type": "Point",
    "coordinates": [103.8525342, 1.323241]
  },
  "properties": {
    "rova_id": "0095607c-aa9b-42dc-a19c-2b0a291b2596",
    "osm_type": "node",
    "osm_id": 11818534979,
    "osm_version": 1,
    "osm_url": "https://www.openstreetmap.org/node/11818534979",
    "osm_refs": [
      {"type": "node", "id": 11818534979, "role": "primary"}
    ],
    "name": "Sim Kwong Ho shophouses",
    "alt_names": [],
    "localized_names": {},
    "category": "tourist_attraction",
    "subcategory": null,
    "country_code": "SG",
    "admin_region": "Novena",
    "locality": "Singapore",
    "place_id": "3250f4cc-bcac-4c09-9134-d515f40bcaa9",
    "timezone": "Asia/Singapore",
    "rep_point": [103.8525342, 1.323241],
    "boundary_type": "none",
    "boundary_confidence": null,
    "boundary_source_ref": null,
    "boundary_flags": [],
    "boundary_area_m2": null,
    "boundary_updated_at": null,
    "website": null,
    "opening_hours_raw": null,
    "opening_hours": null,
    "status": "active",
    "inactive_reason": null,
    "record_source": "openstreetmap",
    "record_source_ref": "node/11818534979",
    "source_updated_at": "2024-04-15T12:28:49Z",
    "last_synced_at": "2026-12-25T10:40:28Z"
  }
}
```


### 2.3 Inactive venue: Memorial for the Victims of the Konfrantasi, Singapore (node/4682910166)

Removed from OpenStreetMap after it was imported (`inactive_reason` source_removed); kept with its last known data.

```json
{
  "type": "Feature",
  "id": "21c39c40-5aa4-4a09-96b1-7bc8df4d0217",
  "geometry": {
    "type": "Point",
    "coordinates": [103.8472677, 1.2984704]
  },
  "properties": {
    "rova_id": "21c39c40-5aa4-4a09-96b1-7bc8df4d0217",
    "osm_type": "node",
    "osm_id": 4682910166,
    "osm_version": 3,
    "osm_url": "https://www.openstreetmap.org/node/4682910166",
    "osm_refs": [
      {"type": "node", "id": 4682910166, "role": "primary"}
    ],
    "name": "Memorial for the Victims of the Konfrantasi",
    "alt_names": [],
    "localized_names": {},
    "category": "monument",
    "subcategory": "stele",
    "country_code": "SG",
    "admin_region": "Museum",
    "locality": "Singapore",
    "place_id": "00ef2f3b-760b-42e3-9948-945009a0e181",
    "timezone": "Asia/Singapore",
    "rep_point": [103.8472677, 1.2984704],
    "boundary_type": "none",
    "boundary_confidence": null,
    "boundary_source_ref": null,
    "boundary_flags": [],
    "boundary_area_m2": null,
    "boundary_updated_at": null,
    "website": null,
    "opening_hours_raw": null,
    "opening_hours": null,
    "status": "inactive",
    "inactive_reason": "source_removed",
    "record_source": "openstreetmap",
    "record_source_ref": "node/4682910166",
    "source_updated_at": "2025-09-05T16:55:01Z",
    "last_synced_at": "2026-12-25T09:21:47Z"
  }
}
```


## 3. Properties

Each line is an RFC 7946 Feature with `type`, `id` (= `rova_id`), `geometry` and `properties`, nothing else.
Descriptions: `SCHEMA.md` (shipped with every release).

**Venues** (32 properties, always all present, in this order; missing values `null`, empty arrays/objects):

| # | Property | Type |
|---:|---|---|
| 1 | `rova_id` | string (UUID) |
| 2 | `osm_type` | string |
| 3 | `osm_id` | integer |
| 4 | `osm_version` | integer or null |
| 5 | `osm_url` | string |
| 6 | `osm_refs` | array of {type, id, role} |
| 7 | `name` | string |
| 8 | `alt_names` | array of string |
| 9 | `localized_names` | object |
| 10 | `category` | string |
| 11 | `subcategory` | string or null |
| 12 | `country_code` | string |
| 13 | `admin_region` | string or null |
| 14 | `locality` | string or null |
| 15 | `place_id` | string (UUID) or null |
| 16 | `timezone` | string or null |
| 17 | `rep_point` | [longitude, latitude] |
| 18 | `boundary_type` | string |
| 19 | `boundary_confidence` | string or null |
| 20 | `boundary_source_ref` | string or null |
| 21 | `boundary_flags` | array of string |
| 22 | `boundary_area_m2` | number or null |
| 23 | `boundary_updated_at` | string (UTC) or null |
| 24 | `website` | string or null |
| 25 | `opening_hours_raw` | string or null |
| 26 | `opening_hours` | array of {day, open, close} or null |
| 27 | `status` | string |
| 28 | `inactive_reason` | string or null |
| 29 | `record_source` | string |
| 30 | `record_source_ref` | string |
| 31 | `source_updated_at` | string (UTC) or null |
| 32 | `last_synced_at` | string (UTC) or null |

**Places** (9 properties):

| # | Property | Type |
|---:|---|---|
| 1 | `rova_id` | string (UUID) |
| 2 | `kind` | string |
| 3 | `name` | string |
| 4 | `admin_name` | string or null |
| 5 | `country_code` | string |
| 6 | `rep_point` | [longitude, latitude] |
| 7 | `osm_ref` | string |
| 8 | `osm_url` | string |
| 9 | `updated_at` | string (UTC) or null |


Geometry: `MultiPolygon` (exterior rings counter-clockwise, holes clockwise) for 788,334 venues with a mapped
(785,328) or associated (3,006) boundary and for all 176,142 places; `Point` for 411,346 point-only venues.

## 4. Deliberately excluded

| Excluded | Why |
|---|---|
| Crowd levels, predictions, visit-time data, BestTime data, crowd-contribution eligibility | Not OpenStreetMap data. Crowd data comes from ROVA contributors (personal-data rules apply) and third-party providers whose terms do not allow republication. Independent databases under the Collective Database reading (OSM_LICENSING.md § 3) |
| All user data: accounts, e-mail addresses, saved places (wishlists), footprints, photos, reports, votes | Personal data; never part of the venue database. The exporter reads only `destinations`, `destination_osm_refs`, `places`, `data_sources`, `venue_ingestion_runs` and `timezone_areas` |
| `is_hidden_gem`, `geofence_radius_m` | ROVA editorial curation and product settings, not derived from OSM |
| Descriptions (Wikidata), photos (Wikimedia Commons) | Separate sources with their own licences, not OSM; referenced by ROVA id only |
| `content_hash`, `last_import_run_id`, `source_id`, `hours_source_id`, `hours_verified_at`, run statistics | Internal processing columns, meaningless outside ROVA |
| Opening hours from sources other than OSM | Only OSM-parsed hours are exported (`opening_hours` is null otherwise) |
| Rows from simulated (demo) data sources, destinations without OSM identity | Not OSM-derived; the development database has 0 simulated sources and every destination has an OSM identity |
| Local file paths of imports | Not published. Extracts imported from local copies of the Geofabrik files (India, Malaysia/Singapore/Brunei, United Kingdom) carry the registry's public Geofabrik URL with `url_source: "registry (local copy imported)"`; the others carry the run's URL (`url_source: "run"`) |
| 224 synthetic `country` places with negative relation ids (ES 17, FR 13, IN 35, MY 15, NL 12, PH 82, US 50) | Not OSM objects: copies of state boundaries that the importer used as a stand-in national area when the national relation could not be assembled. Found by this validation; see § 6 |

## 5. Validation results

`backend/scripts/ci/open_data_validate.py` reads only the export directory and, with `--database-url`, read-only
counts from PostgreSQL. It does not import the export code. Result on the full export: **ok, 0 failed checks**
(116 s wall, 211 MiB peak RSS, 8 worker processes).

| Check | Result |
|---|---|
| Every line a GeoJSON Feature with exactly `type`, `id`, `geometry`, `properties` | 1,375,822 lines, all valid |
| Geometry types | 964,476 MultiPolygon, 411,346 Point; no other type |
| Coordinates | all finite, longitude −180…180, latitude −90…90 |
| Rings | 1,394,771 rings (98,603,067 positions), all ≥ 4 positions and closed; every exterior ring counter-clockwise, all 288,172 holes clockwise; no zero-area ring; no ring crossing the antimeridian |
| Properties | exactly the SCHEMA.md fields, in order, on every feature; required fields present |
| Forbidden keys (`is_hidden_gem`, `geofence_radius_m`, `crowd*`, `user*`, wishlist, footprint, `content_hash`, `last_import_run_id`, BestTime, `crowd_contribution_eligible`, `description`, `photo*`) | none at any nesting level |
| Value rules | `osm_url` matches `osm_type`/`osm_id` (all ids positive); active venues have no `inactive_reason`; `boundary_type` none ⇔ Point; country of each feature = country of its file; ids strictly increasing within and across parts |
| References | all 96,737 distinct venue `place_id` values refer to an exported place |
| Test / simulated data | 0 names starting with `TEST`; 0 rows from simulated sources in the database |
| manifest.json | path, asset name, part numbering, bytes, sha256 and feature counts match all 31 data files; totals, countries and the 4 document hashes match; no unlisted file |
| SHA256SUMS | 36 entries (every release file except `SHA256SUMS` itself), all match |
| gzip | all files decompress, CRC ok, header mtime 0 |
| Sizes | largest 94,299,421 bytes; none above the 90 MiB part cap, the GitHub 100 MiB git limit or the 2 GiB asset limit |
| LICENSE | the text after the header has SHA-256 `607680718977f6f6c9607972afd98f208573f19251315ed1362a8589b51beaf5` = pinned ODbL 1.0 text (re-fetched from opendatacommons.org on 2026-12-25: same hash) |
| Attribution | `ATTRIBUTION.md`, `README.md` and the LICENSE header contain "© OpenStreetMap contributors" and `https://www.openstreetmap.org/copyright`; the manifest carries both |
| Counts vs database | for all 14 countries: venues, active, inactive and places equal the database (destinations with OSM identity from non-simulated sources; `osm-boundaries` places that are OSM relations) |
| Determinism | Singapore exported twice: data files and the 4 documents byte-identical (and identical to the full export); manifests differ only in `exported_at`. The venue data files of the two full exports (before and after the fix) were also identical |

**Private-data separation** (grep over the 3.79 GB of decompressed data plus manifest and documents):

* No key outside SCHEMA.md exists (checked per feature).
* No internal host name, local path, database URL, `localhost`/`127.0.0.1`, `rova_test`, `ROVA_*` variable or
  BestTime reference in data or manifest. Text hits for "crowd" (e.g. "Crowder Mountain"), "user", "photo",
  "footprint", "/projects/" (website paths such as `https://www.uwa.edu.au/projects/...`), "sandbox"
  ("The Sandbox" playgrounds) and "kiro" ("Kiro Maru 1 Memorial") are all OpenStreetMap names, localities or
  website values.
* E-mail addresses: 9 lines contain an address, all inside OpenStreetMap `website` values as mapped (for example
  museum contact addresses, and malformed tags like `http://<name>@gmail.com`). None is a ROVA user address.
  The development database has no user accounts (0 rows in `users`; 0 e-mail addresses in `auth_identities`,
  `support_requests`, `creator_applications`), so the user check is structural there: the exporter never reads
  those tables.
* `README.md` mentions BestTime once, on purpose, in "What is not included".

## 6. Bug found and fixed while validating

The first full export contained **224 places with negative OSM relation ids** (`"osm_ref": "relation/-161961"`,
kind `country`, named after a state, e.g. "Colorado"), whose `osm_url` would have been broken links.
Cause: when Geofabrik's extract cannot assemble a country's national relation, the importer stands the states in
for the national area under negative ids (`staging.assign_admin`), and `upsert_places` then stored those stand-ins
as `country` places. They duplicate the real state places and are referenced by no venue.

Fix: the export selects only places whose `source_ref` is a positive OSM relation (`open_data.py`, all four place
queries and the venue `place_id`), and the importer no longer stores the stand-ins (`upsert.py`,
`a.osm_id > 0`). Regression tests: `test_synthetic_negative_relation_places_are_not_exported`
(`tests/test_venue_open_data.py`) and `test_country_area_from_subdivisions_creates_no_synthetic_places`
(`tests/test_venue_pipeline.py`). Both fail without the fix.

**Existing rows removed by migration `0010`** (`backend/migrations/versions/20261225_0010_remove_synthetic_country_places.py`,
data-only and idempotent). It deletes the stand-in rows (source `osm-boundaries`, `source_ref` `relation/-<id>`,
not referenced by `destinations`, `map_regions` or `local_awareness_reports`). Development database: 224 → 0. No
manual SQL is needed: every database, including a future production database, gets the cleanup with
`alembic upgrade head`. Migration round trip on `rova_test` (0010 → 0007 → head) and `alembic check`: clean.

**Final export re-run after the fix and the migration** (2026-12-25, exported 16:34:43 UTC, same directory, not
published): 1,199,680 venues (1,199,403 active, 277 inactive), 176,142 places, 31 data files; validator `ok`, 0
failed checks; export wall time 499 s. The place count is unchanged because the export already excluded the 224
rows. All 31 data files and the 4 documents have the same SHA-256 as in § 1.2. Only `manifest.json` changed
(16,953 bytes, sha256 `1f8d26e4d9356345b3aa1ad6543a2aca45ccc147d8129308d2aaa8f874af0521`; with it `SHA256SUMS`):
besides the new `exported_at`, extracts imported from local copies of the Geofabrik files (India, the Goa region,
Malaysia/Singapore/Brunei, United Kingdom) now carry the registry's public Geofabrik URL with
`"url_source": "registry (local copy imported)"`; all other extracts carry the run's URL with `"url_source": "run"`.
This supersedes the `url: null` note in § 4 ("Local file paths of imports") and makes step 6 of § 9 unnecessary.

## 7. Export run measurements

| Run | Wall time | Peak RSS | Output |
|---|---:|---:|---|
| `--dry-run` (estimate; two runs) | 1.6 s, 8.2 s | 88 MiB | estimate 1,117 MiB total (model; actual 927 MiB) |
| Full export, 14 countries (after the fix; re-run after migration 0010: 499 s) | 495.9 s | 179.8 MiB | 31 data files, 972,074,033 bytes, 1,199,680 venues, 176,142 places |
| Full export, first run (before the fix) | 529.1 s | 171.8 MiB | 974,534,260 bytes incl. documents, 176,366 places |
| Singapore only (×2) | 2.0 s, 1.6 s | 95 MiB | byte-identical data |
| Validation of the full export | 116.4 s | 211.5 MiB | ok |

Wall time and peak RSS measured around the `uv run` process (largest single process, `ru_maxrss`), PostgreSQL
server excluded; Kiro Cloud sandbox, 8 CPUs. Parts: only Canada (2 parts: 89.84 + 76.96 MiB) and the US
(3 parts: 89.93 + 89.52 + 41.46 MiB) are split; every other country is a single file per kind.

## 8. GitHub limits

| Limit (GitHub docs, "About releases" re-checked 2026-12-25; "About large files") | This release |
|---|---|
| Release asset < 2 GiB each | largest 94,299,421 bytes (4.4 % of the limit) |
| ≤ 1000 assets per release | 37 |
| No limit on total release size or bandwidth | 927 MiB per release |
| Git: warning at 50 MiB, block at 100 MiB per file; repository ideally < 1 GB | data not committed (`.gitignore`); the repository holds 8 documents (46.9 kB) + `manifest.json` (16 kB). Even the data files would each be below 100 MiB |
| Single push ≤ 2 GiB | documents only |

## 9. Steps that still need approval (nothing below has been done)

1. **Founder approval** of the content above (OSM_LICENSING.md, open item 1). A legal review is recommended
   before the first release (PUBLISHING.md).
2. **Repository creation** under the decided owner `TirthC27`: public, named `ROVA-OpenData` (command in
   PUBLISHING.md, "One-time setup"). Not created yet.
3. **Official public contact e-mail**: replace the `<CONTACT EMAIL: …>` placeholder in `README.md` of the
   repository and of the release (PUBLISHING.md step 3).
4. Export from the **production** database (not this development copy) into a new directory, run
   `scripts/ci/open_data_validate.py <dir> --database-url …`, then create the release with the 37 assets and
   commit the documents, `manifest.json` and a CHANGELOG entry.
5. Set `ROVA_OPEN_DATA_URL=https://github.com/TirthC27/ROVA-OpenData` in production so the API returns
   `attributions[].database_url` (today `null`, confirmed by the restore smoke test).
6. No manual cleanup: migration 0010 removes the 224 synthetic places on any database (§ 6).
