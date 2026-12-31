# Venues without a timezone: remote Australian territories

Status on 2026-12-25 after the B-33 refresh (all 13 extracts on venue rules v3; timezone polygons
timezone-boundary-builder 2026f, 419 zones, 71,538 parts), development database. The check query is at the end
of this file.

## Counts

**72 active venues have `timezone = null`, all of them in Australia (`country_code = AU`).** No other country has
one, and no inactive venue does either.

| Territory (by coordinates) | Bounding box used | Venues | Nearest timezone polygon (geography distance) |
|---|---|---|---|
| Heard Island and McDonald Islands | lon 72.5–74.0, lat −53.3 to −52.8 | 64 | Indian/Kerguelen, 381.0–430.6 km |
| Ashmore Reef (Ashmore and Cartier Islands) | lon 122.9–123.2, lat −12.3 to −12.1 | 6 | Asia/Makassar (Indonesia), 110.5–118.6 km |
| Cartier Island (Ashmore and Cartier Islands) | lon 123.5–123.6, lat −12.6 to −12.5 | 2 | Australia/Perth, 151.3–151.5 km |
| Anywhere else | | 0 | |
| **Total** | | **72** | |

Every venue inside these boxes has a null timezone: 64 of 64 in the Heard/McDonald box and 8 of 8 in the
Ashmore/Cartier boxes. `admin_region` agrees with the coordinates for all 72 venues. Categories:
natural_attraction 18, mountain_peak 17, island 13, beach 10, bay 7, nature_reserve 5, mountain_pass 1, lake 1. None of them has opening hours (`opening_hours` and
`opening_hours_raw` are null for all 72), so `open_now` is never computed for them.

The distance is the geography distance to the nearest `timezone_areas` part, the minimum over the 50 parts
nearest in the GiST index. The loader's fallback assigns the nearest zone only within 25 km. The nearest polygon
is 110–431 km away, and for Ashmore Reef it belongs to another country.

## Reconciliation with earlier statements

| Source | Statement | Explanation |
|---|---|---|
| SPRINT1_CORRECTIONS.md (backfill, before B-33) | "71 unresolved"; "The 71 venues without a zone are all in Australia" | Correct at the time. The B-33 baseline (`b33_baseline/timezone_nulls.csv`, 11:30 UTC, before run 92) has 63 in Heard Island and McDonald Islands and 8 in Ashmore and Cartier Islands |
| coverage_report.json (10:50 UTC, before B-33) | AU `without_timezone` 71 | Same 71 venues |
| final_verification.json (10:56 UTC) | AU `with_timezone` 68,277 of 68,348 (99.9 %) | 68,348 − 68,277 = 71, the same venues |
| Earlier summaries: "71 AU venues without timezone, all Heard/McDonald and Ashmore/Cartier" | 71 | Correct before B-33: 63 + 8 |
| DOCKER_TIMEZONE_VALIDATION.md | 4 unresolved of 36 CI venues | These are 4 synthetic `TEST` points (Heard Island, McDonald Islands, Ashmore Reef West Islet, Cartier Island), one per island group. They test the lookup and are not a count of real venues. Their nearest-polygon distances (419.3, 382.4, 114.4 and 151.5 km) match the real venues here |
| **Now, after B-33** (regenerated coverage_report.json: AU `without_timezone` 72) | **72** | All 71 earlier venues are still null (same ids), plus **Budd Pass** (`mountain_pass`, node/2854192031, Heard Island). Australia run 92 imported it as a new venue, because rules v3 added mountain passes. Split: 64 Heard/McDonald (63 + 1), 6 Ashmore Reef, 2 Cartier Island |

## Why null is geographically legitimate

* **The tz database sets no civil time for these territories.** From the tz database (`eggert/tz`, branch
  `main`, commit `8ddc342da873577625dd56cc5769dc168fc03907` of 2026-12-19):

  `antarctica`:

  ```
  # Australia - territories
  # Heard Island, McDonald Islands (uninhabited)
  #	previously sealers and scientific personnel wintered
  #	Margaret Turner reports
  #	https://web.archive.org/web/20021204222245/http://www.dstc.qut.edu.au/DST/marg/daylight.html
  #	(1999-09-30) that they're UT +05, with no DST;
  #	presumably this is when they have visitors.
  ```

  `australasia`:

  ```
  # Australian miscellany
  #
  # Ashmore Is, Cartier
  # no indigenous inhabitants; only seasonal caretakers
  # no times are set
  ```

  Neither territory has a `Zone` entry. Heard Island and McDonald Islands has only the 1999 report of UT+05
  "when they have visitors"; for Ashmore and Cartier, "no times are set".
* **The timezone polygons omit them by design.** timezone-boundary-builder leaves out some uninhabited islands,
  and its land polygons stop at territorial waters. None of the 72 points lies in a polygon. The nearest polygons
  belong to other places: Kerguelen (French Southern Lands), Indonesia (Asia/Makassar) and mainland Western
  Australia (Australia/Perth).
* **Any value would be invented.** `Indian/Kerguelen` and `Asia/Makassar` are other territories' zones.
  `Australia/Perth` would be a guess for Cartier Island alone. The `Etc/GMT-5` and `Etc/GMT-8` values from the
  with-oceans dataset are nautical time bands, not civil time (DOCKER_TIMEZONE_VALIDATION.md).

## Policy

* `destinations.timezone` stays **null** for these venues. The importer never fills them from a nearby or a
  country zone: `AU` has `timezone: null` in `venues/config/countries.yaml`, and the polygon fallback is limited
  to 25 km.
* The API returns `timezone: null`. `opening_hours.open_now` is `null` whenever the timezone is null
  (`discovery/service.py: opening_hours`), so no local time is guessed. The CI check confirmed this with TEST
  Heard Island and verified hours.
* No fabricated zone, and no dataset-wide switch to the with-oceans polygons. If the product ever needs a value,
  add a reviewed per-territory override and document it here. The only one tzdb supports is `HM → Etc/GMT-5`,
  from the 1999 report. Ashmore and Cartier get none, because tzdb says "no times are set".
* Any other venue that ends up with a null timezone is a defect to investigate. After each refresh, the query below (or
  `coverage_report.json` → `timezones_by_country[].without_timezone`) should show only these territories.

## The 72 venues

### Heard Island and McDonald Islands (64)

| # | Name | Category | Lat, lon | admin_region | OSM ref | Nearest timezone polygon (km) |
|---|---|---|---|---|---|---|
| 1 | Abbotsmith Glacier | natural_attraction | -53.10833, 73.43795 | Heard Island and McDonald Islands | [relation/3633166](https://www.openstreetmap.org/relation/3633166) | Indian/Kerguelen, 417.9 |
| 2 | Allison Glacier | natural_attraction | -53.08186, 73.44291 | Heard Island and McDonald Islands | [way/272536841](https://www.openstreetmap.org/way/272536841) | Indian/Kerguelen, 415.6 |
| 3 | Anzac Peak | mountain_peak | -52.99798, 73.31595 | Heard Island and McDonald Islands | [node/2855510563](https://www.openstreetmap.org/node/2855510563) | Indian/Kerguelen, 403.1 |
| 4 | Atlas Cove | bay | -53.02386, 73.38729 | Heard Island and McDonald Islands | [node/2762334868](https://www.openstreetmap.org/node/2762334868) | Indian/Kerguelen, 408.1 |
| 5 | Baudissin Glacier | natural_attraction | -53.05034, 73.45036 | Heard Island and McDonald Islands | [way/272536842](https://www.openstreetmap.org/way/272536842) | Indian/Kerguelen, 412.9 |
| 6 | Black Rock | island | -53.01716, 73.56965 | Heard Island and McDonald Islands | [way/1189552913](https://www.openstreetmap.org/way/1189552913) | Indian/Kerguelen, 414.1 |
| 7 | Brown Glacier | natural_attraction | -53.08653, 73.62086 | Heard Island and McDonald Islands | [way/272332911](https://www.openstreetmap.org/way/272332911) | Indian/Kerguelen, 422.4 |
| 8 | Budd Pass | mountain_pass | -53.14052, 73.53585 | Heard Island and McDonald Islands | [node/2854192031](https://www.openstreetmap.org/node/2854192031) | Indian/Kerguelen, 424.4 |
| 9 | Budd Peak | mountain_peak | -53.11838, 73.55303 | Heard Island and McDonald Islands | [node/2772303785](https://www.openstreetmap.org/node/2772303785) | Indian/Kerguelen, 422.9 |
| 10 | Campbell Peak | mountain_peak | -53.09278, 73.54808 | Heard Island and McDonald Islands | [node/2854192032](https://www.openstreetmap.org/node/2854192032) | Indian/Kerguelen, 420.4 |
| 11 | Capsize Beach | beach | -53.16192, 73.64284 | Heard Island and McDonald Islands | [way/281574825](https://www.openstreetmap.org/way/281574825) | Indian/Kerguelen, 430.3 |
| 12 | Cave Bay | bay | -53.03670, 73.36834 | Heard Island and McDonald Islands | [node/2855510567](https://www.openstreetmap.org/node/2855510567) | Indian/Kerguelen, 408.6 |
| 13 | Challenger Glacier | natural_attraction | -53.05777, 73.48753 | Heard Island and McDonald Islands | [way/272536843](https://www.openstreetmap.org/way/272536843) | Indian/Kerguelen, 414.9 |
| 14 | Compton Glacier | natural_attraction | -53.07780, 73.60760 | Heard Island and McDonald Islands | [relation/3633444](https://www.openstreetmap.org/relation/3633444) | Indian/Kerguelen, 421.1 |
| 15 | Corinthian Bay | bay | -53.02131, 73.44908 | Heard Island and McDonald Islands | [node/2762334885](https://www.openstreetmap.org/node/2762334885) | Indian/Kerguelen, 410.1 |
| 16 | Deacock Glacier | natural_attraction | -53.16623, 73.51883 | Heard Island and McDonald Islands | [way/272271260](https://www.openstreetmap.org/way/272271260) | Indian/Kerguelen, 426.2 |
| 17 | Downes Glacier | natural_attraction | -53.05358, 73.52253 | Heard Island and McDonald Islands | [relation/3738218](https://www.openstreetmap.org/relation/3738218) | Indian/Kerguelen, 415.8 |
| 18 | Drury Rock | island | -52.92797, 73.58747 | Heard Island and McDonald Islands | [way/272244722](https://www.openstreetmap.org/way/272244722) | Indian/Kerguelen, 406.6 |
| 19 | Ealey Glacier | natural_attraction | -53.05976, 73.55723 | Heard Island and McDonald Islands | [relation/3633735](https://www.openstreetmap.org/relation/3633735) | Indian/Kerguelen, 417.6 |
| 20 | Fairchild Beach | beach | -53.05383, 73.65145 | Heard Island and McDonald Islands | [way/281467580](https://www.openstreetmap.org/way/281467580) | Indian/Kerguelen, 420.6 |
| 21 | Fiftyone Glacier | natural_attraction | -53.15128, 73.55702 | Heard Island and McDonald Islands | [relation/3633092](https://www.openstreetmap.org/relation/3633092) | Indian/Kerguelen, 426.2 |
| 22 | Fremantle Peak | mountain_peak | -53.08675, 73.50677 | Heard Island and McDonald Islands | [node/2854192042](https://www.openstreetmap.org/node/2854192042) | Indian/Kerguelen, 418.3 |
| 23 | Gilchrist Aiguilles | mountain_peak | -53.01513, 73.33555 | Heard Island and McDonald Islands | [node/2855510570](https://www.openstreetmap.org/node/2855510570) | Indian/Kerguelen, 405.4 |
| 24 | Gilchrist Beach | beach | -53.03526, 73.60640 | Heard Island and McDonald Islands | [way/281467587](https://www.openstreetmap.org/way/281467587) | Indian/Kerguelen, 417.2 |
| 25 | Gotley Glacier | natural_attraction | -53.13512, 73.51014 | Heard Island and McDonald Islands | [relation/3633116](https://www.openstreetmap.org/relation/3633116) | Indian/Kerguelen, 423.0 |
| 26 | Hayter Peak | mountain_peak | -53.01186, 73.33435 | Heard Island and McDonald Islands | [node/2855510571](https://www.openstreetmap.org/node/2855510571) | Indian/Kerguelen, 405.1 |
| 27 | Heard Island | island | -53.08307, 73.53250 | Heard Island and McDonald Islands | [way/188546159](https://www.openstreetmap.org/way/188546159) | Indian/Kerguelen, 418.9 |
| 28 | Heard and McDonald Islands World Heritage Area | nature_reserve | -53.04879, 73.21965 | Heard Island and McDonald Islands | [relation/8449400](https://www.openstreetmap.org/relation/8449400) | Indian/Kerguelen, 404.6 |
| 29 | Hoseason Beach | beach | -53.02968, 73.45922 | Heard Island and McDonald Islands | [way/281574834](https://www.openstreetmap.org/way/281574834) | Indian/Kerguelen, 411.2 |
| 30 | Jacka Glacier | natural_attraction | -53.00154, 73.31553 | Heard Island and McDonald Islands | [way/281574835](https://www.openstreetmap.org/way/281574835) | Indian/Kerguelen, 403.5 |
| 31 | Lied Glacier | natural_attraction | -53.12576, 73.47418 | Heard Island and McDonald Islands | [relation/3633138](https://www.openstreetmap.org/relation/3633138) | Indian/Kerguelen, 420.8 |
| 32 | Little Matterhorn | mountain_peak | -53.06825, 73.50044 | Heard Island and McDonald Islands | [node/2854192045](https://www.openstreetmap.org/node/2854192045) | Indian/Kerguelen, 416.3 |
| 33 | Long Beach | beach | -53.18996, 73.51475 | Heard Island and McDonald Islands | [way/281467589](https://www.openstreetmap.org/way/281467589) | Indian/Kerguelen, 428.3 |
| 34 | Macey Cone | mountain_peak | -52.98225, 73.26374 | Heard Island and McDonald Islands | [node/2855510573](https://www.openstreetmap.org/node/2855510573) | Indian/Kerguelen, 399.8 |
| 35 | Mawson Peak | mountain_peak | -53.10424, 73.51667 | Heard Island and McDonald Islands | [node/2774722248](https://www.openstreetmap.org/node/2774722248) | Indian/Kerguelen, 420.3 |
| 36 | McDonald Island | island | -53.04236, 72.59937 | Heard Island and McDonald Islands | [way/164827841](https://www.openstreetmap.org/way/164827841) | Indian/Kerguelen, 383.6 |
| 37 | Mechanics Bay | bay | -53.01580, 73.51929 | Heard Island and McDonald Islands | [node/2762334890](https://www.openstreetmap.org/node/2762334890) | Indian/Kerguelen, 412.1 |
| 38 | Meyer Rock | island | -53.02271, 72.58006 | Heard Island and McDonald Islands | [way/126783452](https://www.openstreetmap.org/way/126783452) | Indian/Kerguelen, 381.0 |
| 39 | Morgan Island | island | -53.01776, 73.57011 | Heard Island and McDonald Islands | [way/281467592](https://www.openstreetmap.org/way/281467592) | Indian/Kerguelen, 414.2 |
| 40 | Mount Andree | mountain_peak | -53.03324, 73.36882 | Heard Island and McDonald Islands | [node/2855510575](https://www.openstreetmap.org/node/2855510575) | Indian/Kerguelen, 408.3 |
| 41 | Mount Aubert de la Rue | mountain_peak | -53.02369, 73.37242 | Heard Island and McDonald Islands | [node/2855510576](https://www.openstreetmap.org/node/2855510576) | Indian/Kerguelen, 407.6 |
| 42 | Mount Dixon | mountain_peak | -52.99699, 73.28690 | Heard Island and McDonald Islands | [node/1261020394](https://www.openstreetmap.org/node/1261020394) | Indian/Kerguelen, 402.0 |
| 43 | Mount Drygalski | mountain_peak | -53.03857, 73.39851 | Heard Island and McDonald Islands | [node/2855510577](https://www.openstreetmap.org/node/2855510577) | Indian/Kerguelen, 409.9 |
| 44 | Mount Olsen | mountain_peak | -53.01198, 73.34089 | Heard Island and McDonald Islands | [node/2762334892](https://www.openstreetmap.org/node/2762334892) | Indian/Kerguelen, 405.3 |
| 45 | Mount Separation | mountain_peak | -53.07945, 73.56415 | Heard Island and McDonald Islands | [node/2854192046](https://www.openstreetmap.org/node/2854192046) | Indian/Kerguelen, 419.7 |
| 46 | Nares Glacier | natural_attraction | -53.04782, 73.46886 | Heard Island and McDonald Islands | [way/281467593](https://www.openstreetmap.org/way/281467593) | Indian/Kerguelen, 413.3 |
| 47 | Red Island | island | -52.96700, 73.30594 | Heard Island and McDonald Islands | [way/281574838](https://www.openstreetmap.org/way/281574838) | Indian/Kerguelen, 399.8 |
| 48 | Round Hill | mountain_peak | -53.07016, 73.64605 | Heard Island and McDonald Islands | [node/2854195654](https://www.openstreetmap.org/node/2854195654) | Indian/Kerguelen, 421.9 |
| 49 | Sail Rock | island | -52.90311, 73.56846 | Heard Island and McDonald Islands | [way/281467599](https://www.openstreetmap.org/way/281467599) | Indian/Kerguelen, 403.6 |
| 50 | Scarlet Hill | mountain_peak | -53.09616, 73.66618 | Heard Island and McDonald Islands | [node/2854195655](https://www.openstreetmap.org/node/2854195655) | Indian/Kerguelen, 425.0 |
| 51 | Schmidt Glacier | natural_attraction | -53.05517, 73.42811 | Heard Island and McDonald Islands | [way/272536844](https://www.openstreetmap.org/way/272536844) | Indian/Kerguelen, 412.5 |
| 52 | Sealers Beach | beach | -53.12789, 73.73824 | Heard Island and McDonald Islands | [way/281467601](https://www.openstreetmap.org/way/281467601) | Indian/Kerguelen, 430.6 |
| 53 | Sealers Corner | beach | -53.02414, 73.41053 | Heard Island and McDonald Islands | [way/281574840](https://www.openstreetmap.org/way/281574840) | Indian/Kerguelen, 409.0 |
| 54 | Shag Island | island | -52.91806, 73.58327 | Heard Island and McDonald Islands | [way/272244723](https://www.openstreetmap.org/way/272244723) | Indian/Kerguelen, 405.5 |
| 55 | Skua Beach | beach | -53.08319, 73.67592 | Heard Island and McDonald Islands | [way/281467602](https://www.openstreetmap.org/way/281467602) | Indian/Kerguelen, 424.2 |
| 56 | South West Bay | bay | -53.05679, 73.37235 | Heard Island and McDonald Islands | [node/2762336023](https://www.openstreetmap.org/node/2762336023) | Indian/Kerguelen, 410.7 |
| 57 | Spit Bay | bay | -53.10036, 73.74785 | Heard Island and McDonald Islands | [node/2762336026](https://www.openstreetmap.org/node/2762336026) | Indian/Kerguelen, 428.5 |
| 58 | Stephenson Glacier | natural_attraction | -53.10223, 73.60622 | Heard Island and McDonald Islands | [relation/3633406](https://www.openstreetmap.org/relation/3633406) | Indian/Kerguelen, 423.4 |
| 59 | Sydney Cove | bay | -52.97259, 73.31106 | Heard Island and McDonald Islands | [node/2855510777](https://www.openstreetmap.org/node/2855510777) | Indian/Kerguelen, 400.6 |
| 60 | Try Pot Beach | beach | -53.10469, 73.71775 | Heard Island and McDonald Islands | [way/281467603](https://www.openstreetmap.org/way/281467603) | Indian/Kerguelen, 427.7 |
| 61 | Vahsel Glacier | natural_attraction | -53.07058, 73.43562 | Heard Island and McDonald Islands | [way/272536845](https://www.openstreetmap.org/way/272536845) | Indian/Kerguelen, 414.2 |
| 62 | Walrus Beach | beach | -53.02412, 73.39352 | Heard Island and McDonald Islands | [way/281574841](https://www.openstreetmap.org/way/281574841) | Indian/Kerguelen, 408.4 |
| 63 | Winston Glacier | natural_attraction | -53.13217, 73.60962 | Heard Island and McDonald Islands | [relation/3633407](https://www.openstreetmap.org/relation/3633407) | Indian/Kerguelen, 426.3 |
| 64 | Winston Lagoon | lake | -53.14971, 73.65988 | Heard Island and McDonald Islands | [relation/3623785](https://www.openstreetmap.org/relation/3623785) | Indian/Kerguelen, 429.8 |

### Ashmore Reef (6)

| # | Name | Category | Lat, lon | admin_region | OSM ref | Nearest timezone polygon (km) |
|---|---|---|---|---|---|---|
| 1 | Ashmore Reef Marine Park | nature_reserve | -12.25498, 123.09237 | Ashmore and Cartier Islands | [relation/8426818](https://www.openstreetmap.org/relation/8426818) | Asia/Makassar, 117.8 |
| 2 | Ashmore Reef Recreational Use Zone | nature_reserve | -12.20455, 122.96557 | Ashmore and Cartier Islands | [relation/8602325](https://www.openstreetmap.org/relation/8602325) | Asia/Makassar, 110.5 |
| 3 | Ashmore Reef Sanctuary Zone | nature_reserve | -12.25498, 123.09237 | Ashmore and Cartier Islands | [relation/8602326](https://www.openstreetmap.org/relation/8602326) | Asia/Makassar, 117.8 |
| 4 | East Island | island | -12.26093, 123.09565 | Ashmore and Cartier Islands | [way/25763630](https://www.openstreetmap.org/way/25763630) | Asia/Makassar, 118.6 |
| 5 | Middle Islet | island | -12.26546, 123.03313 | Ashmore and Cartier Islands | [way/25763451](https://www.openstreetmap.org/way/25763451) | Asia/Makassar, 118.0 |
| 6 | West Islet | island | -12.24228, 122.96612 | Ashmore and Cartier Islands | [relation/8426819](https://www.openstreetmap.org/relation/8426819) | Asia/Makassar, 114.7 |

### Cartier Island (2)

| # | Name | Category | Lat, lon | admin_region | OSM ref | Nearest timezone polygon (km) |
|---|---|---|---|---|---|---|
| 1 | Cartier Island | island | -12.53069, 123.55487 | Ashmore and Cartier Islands | [way/27800235](https://www.openstreetmap.org/way/27800235) | Australia/Perth, 151.5 |
| 2 | Cartier Island Marine Park | nature_reserve | -12.53186, 123.55522 | Ashmore and Cartier Islands | [relation/8602327](https://www.openstreetmap.org/relation/8602327) | Australia/Perth, 151.3 |

## Check query

```sql
SELECT d.name, d.category, d.country_code, ST_Y(d.location::geometry) lat, ST_X(d.location::geometry) lon,
       d.admin_region, d.osm_type || '/' || d.osm_id osm_ref, n.tzid nearest_tzid, n.km nearest_km
FROM destinations d
CROSS JOIN LATERAL (
  SELECT c.tzid, round((ST_Distance(d.location, geography(c.geom)) / 1000)::numeric, 1) km
  FROM (SELECT tzid, geom FROM timezone_areas z ORDER BY z.geom <-> d.location::geometry LIMIT 50) c
  ORDER BY ST_Distance(d.location, geography(c.geom)) LIMIT 1) n
WHERE d.status = 'active' AND d.timezone IS NULL
ORDER BY lon, name;
```
