"""PostGIS statements of Lane C. `{s}` is the analytical schema (checked by guard.check_schema); every value is a
bound parameter. Catalogue tables are only read."""

from __future__ import annotations

# Batches split work by a hash of the id so that each one can run on its own connection and be resumed.
BATCH = "mod(abs(hashtext({col}::text)::bigint), :batches) = :batch"

TABLES = """
CREATE SCHEMA IF NOT EXISTS {s};
CREATE UNLOGGED TABLE IF NOT EXISTS {s}.sp_meta (key text PRIMARY KEY, value text NOT NULL);
CREATE UNLOGGED TABLE IF NOT EXISTS {s}.sp_step (step text PRIMARY KEY, rows bigint, seconds float8);
CREATE UNLOGGED TABLE IF NOT EXISTS {s}.sp_dest (id uuid PRIMARY KEY, cc text NOT NULL, status text NOT NULL,
    category text NOT NULL, subcategory text, keys text[] NOT NULL, full_keys text[] NOT NULL,
    tokens text[] NOT NULL, keytext text NOT NULL, website text, area float8, manual boolean NOT NULL,
    has_boundary boolean NOT NULL, name_count int NOT NULL);
CREATE UNLOGGED TABLE IF NOT EXISTS {s}.sp_part (id uuid NOT NULL, is_area boolean NOT NULL,
    geom geometry(Geometry,4326) NOT NULL, geo geography NOT NULL);
CREATE UNLOGGED TABLE IF NOT EXISTS {s}.sp_admin (kind text NOT NULL, cc text NOT NULL, name text NOT NULL,
    geom geometry(Geometry,4326) NOT NULL);
CREATE UNLOGGED TABLE IF NOT EXISTS {s}.sp_name (key text NOT NULL, id uuid NOT NULL);
CREATE UNLOGGED TABLE IF NOT EXISTS {s}.sp_key_count (key text PRIMARY KEY, n int NOT NULL);
CREATE UNLOGGED TABLE IF NOT EXISTS {s}.sp_web_count (website text PRIMARY KEY, n int NOT NULL);
CREATE UNLOGGED TABLE IF NOT EXISTS {s}.sp_same (id uuid NOT NULL, kind text NOT NULL, grp text NOT NULL,
    n int NOT NULL);
CREATE UNLOGGED TABLE IF NOT EXISTS {s}.sp_pair (a uuid NOT NULL, b uuid NOT NULL, PRIMARY KEY (a, b));
CREATE UNLOGGED TABLE IF NOT EXISTS {s}.sp_geo (id uuid PRIMARY KEY, claimed_mapped boolean,
    claimed_country_polygon boolean, near_claimed boolean, swapped_in_claimed boolean, other_country text,
    region_mapped boolean, in_region boolean, place_state text, geometry_type text, empty boolean, valid boolean,
    invalid_reason text, offset_m float8, x_span float8);
CREATE UNLOGGED TABLE IF NOT EXISTS {s}.sp_parent (child uuid PRIMARY KEY, parent uuid NOT NULL, cc text NOT NULL,
    relationship text NOT NULL, confidence text NOT NULL, evidence text NOT NULL);
CREATE UNLOGGED TABLE IF NOT EXISTS {s}.sp_candidate (candidate_id text PRIMARY KEY, group_id text,
    a uuid NOT NULL, b uuid NOT NULL, cc text NOT NULL, tier text NOT NULL, confidence text NOT NULL,
    matching text NOT NULL, conflicting text[] NOT NULL, point_m float8, edge_m float8, overlap float8);
CREATE UNLOGGED TABLE IF NOT EXISTS {s}.sp_group (group_id text PRIMARY KEY, members text[] NOT NULL,
    canonical text, confidence text NOT NULL);
CREATE UNLOGGED TABLE IF NOT EXISTS {s}.sp_result (id uuid PRIMARY KEY, result text NOT NULL)
"""
TABLE_NAMES = ("meta", "step", "dest", "part", "admin", "name", "key_count", "web_count", "same", "pair", "geo",
               "parent", "candidate", "group", "result")  # fmt: skip

SOURCE_SIGNATURE = "SELECT count(*) || '/' || coalesce(max(updated_at)::text, '') FROM destinations"

# Keyset page of the catalogue for name keys (computed in Python with the importer's name_key).
DEST_PAGE = """
SELECT id, country_code, status, category, subcategory, name, alt_names, localized_names, website,
       boundary_area_m2, cardinality(editorial_fields) > 0, boundary IS NOT NULL
FROM destinations WHERE CAST(:after AS uuid) IS NULL OR id > :after ORDER BY id LIMIT :n
"""

# Boundaries are cut into small pieces so that index boxes are tight and distance tests cheap.
PARTS = f"""
INSERT INTO {{s}}.sp_part
SELECT d.id, d.boundary IS NOT NULL, p.geom, p.geom::geography
FROM destinations d
CROSS JOIN LATERAL (
    SELECT d.location::geometry AS geom WHERE d.boundary IS NULL
    UNION ALL
    SELECT ST_Subdivide(ST_MakeValid(d.boundary::geometry), 128) WHERE d.boundary IS NOT NULL
) p
WHERE d.status = 'active' AND NOT ST_IsEmpty(p.geom) AND {BATCH.format(col="d.id")}
"""

ADMIN = """
INSERT INTO {s}.sp_admin
SELECT p.kind, p.country_code, p.name, ST_Subdivide(ST_MakeValid(p.boundary::geometry), 256)
FROM places p WHERE p.kind IN ('country', 'state') AND p.boundary IS NOT NULL
"""

INDEXES = (
    "CREATE INDEX IF NOT EXISTS sp_part_geo ON {s}.sp_part USING gist (geo)",
    "CREATE INDEX IF NOT EXISTS sp_part_geom ON {s}.sp_part USING gist (geom)",
    "CREATE INDEX IF NOT EXISTS sp_part_id ON {s}.sp_part (id)",
    "CREATE INDEX IF NOT EXISTS sp_admin_geom ON {s}.sp_admin USING gist (geom)",
    "CREATE INDEX IF NOT EXISTS sp_name_key ON {s}.sp_name (key)",
    "CREATE INDEX IF NOT EXISTS sp_dest_cc ON {s}.sp_dest (cc)",
    "CREATE INDEX IF NOT EXISTS sp_same_id ON {s}.sp_same (id)",
)

# Degrees that surely cover the 1000 m coastal tolerance below 84 degrees latitude.
_NEAR = """EXISTS (SELECT 1 FROM {s}.sp_admin m WHERE m.cc = d.country_code AND {kind}
    m.geom && ST_Expand({pt}, 0.1) AND (ST_Intersects(m.geom, {pt})
    OR ST_DWithin(m.geom::geography, {pt}::geography, :tol)))"""
_PT = "d.location::geometry"
_SWAP = "ST_SetSRID(ST_MakePoint(ST_Y(d.location::geometry), ST_X(d.location::geometry)), 4326)"

GEO = f"""
INSERT INTO {{s}}.sp_geo
SELECT d.id,
    EXISTS (SELECT 1 FROM {{s}}.sp_admin m WHERE m.cc = d.country_code),
    EXISTS (SELECT 1 FROM {{s}}.sp_admin m WHERE m.cc = d.country_code AND m.kind = 'country'),
    n.near,
    CASE WHEN n.near OR abs(ST_X(d.location::geometry)) > 90 THEN false
         ELSE {_NEAR.format(s="{s}", kind="", pt=_SWAP)} END,
    CASE WHEN n.near THEN NULL ELSE (SELECT min(m.cc) FROM {{s}}.sp_admin m
        WHERE m.cc <> d.country_code AND ST_Intersects(m.geom, d.location::geometry)) END,
    EXISTS (SELECT 1 FROM {{s}}.sp_admin m WHERE m.cc = d.country_code AND m.kind = 'state'
        AND m.name = d.admin_region),
    {_NEAR.format(s="{s}", kind="m.kind = 'state' AND m.name = d.admin_region AND", pt=_PT)},
    CASE WHEN d.place_id IS NULL THEN 'unassigned'
         WHEN pl.country_code <> d.country_code THEN 'country_mismatch'
         WHEN pl.boundary IS NOT NULL AND NOT ST_DWithin(pl.boundary, d.location, :tol, false) THEN 'outside'
         ELSE 'ok' END,
    CASE WHEN d.boundary IS NULL THEN NULL
         WHEN ST_NumGeometries(d.boundary::geometry) > 1 THEN 'MultiPolygon' ELSE 'Polygon' END,
    ST_IsEmpty(d.boundary::geometry),
    v.valid,
    CASE WHEN NOT v.valid THEN regexp_replace(ST_IsValidReason(d.boundary::geometry), '\\[.*', '') END,
    CASE WHEN v.valid THEN ST_Distance(d.boundary, d.location) END,
    ST_XMax(d.boundary::geometry) - ST_XMin(d.boundary::geometry)
FROM destinations d
LEFT JOIN places pl ON pl.id = d.place_id
CROSS JOIN LATERAL (SELECT {_NEAR.format(s="{s}", kind="", pt=_PT)} AS near) n
CROSS JOIN LATERAL (SELECT ST_IsValid(d.boundary::geometry) AS valid) v
WHERE (CAST(:countries AS text[]) IS NULL OR d.country_code = ANY(:countries)) AND {BATCH.format(col="d.id")}
"""

# Identical stored geometry or identical point, as groups.
SAME = """
INSERT INTO {s}.sp_same
SELECT unnest(ids), kind, grp, cardinality(ids) FROM (
    SELECT 'geometry' AS kind, md5(ST_AsEWKB(boundary::geometry)) AS grp, array_agg(id) AS ids
    FROM destinations WHERE boundary IS NOT NULL GROUP BY 2 HAVING count(*) > 1
    UNION ALL
    SELECT 'point', md5(ST_AsEWKB(location::geometry)), array_agg(id)
    FROM destinations GROUP BY 2 HAVING count(*) > 1
) g
"""

KEY_COUNT = "INSERT INTO {s}.sp_key_count SELECT key, count(*) FROM {s}.sp_name GROUP BY key"
WEB_COUNT = """INSERT INTO {s}.sp_web_count
SELECT website, count(*) FROM {s}.sp_dest WHERE website IS NOT NULL AND status = 'active' GROUP BY website"""

_SCOPE = "(CAST(:countries AS text[]) IS NULL OR x.cc = ANY(:countries) OR y.cc = ANY(:countries))"

# Rare name keys within the review radius (common names are only candidates within the near radius below). The pairs
# are built from names first and the distance is tested per pair: OFFSET 0 keeps the test a correlated lookup by id.
# Flattened into a join, the planner measured every part against every part (10^10 rows on the full catalogue).
NAME_PAIRS = f"""
INSERT INTO {{s}}.sp_pair
WITH named AS MATERIALIZED (
    SELECT DISTINCT p.id AS a, q.id AS b
    FROM {{s}}.sp_key_count k
    JOIN {{s}}.sp_name p ON p.key = k.key AND {BATCH.format(col="p.id")}
    JOIN {{s}}.sp_name q ON q.key = k.key AND p.id < q.id
    JOIN {{s}}.sp_dest x ON x.id = p.id AND x.status = 'active'
    JOIN {{s}}.sp_dest y ON y.id = q.id AND y.status = 'active'
    WHERE k.n > 1 AND k.n < :common AND {_SCOPE}
)
SELECT a, b FROM named
WHERE EXISTS (SELECT 1 FROM {{s}}.sp_part g, {{s}}.sp_part h
              WHERE g.id = named.a AND h.id = named.b AND ST_DWithin(g.geo, h.geo, :radius, false) OFFSET 0)
ON CONFLICT DO NOTHING
"""

# Everything within the near radius of each geometry that has name or website evidence in common. The scan is driven
# by the assessed records only, so a scoped run does not walk the world. A pair is taken once: from its smaller id, or
# from its only assessed side when the neighbour is outside the scope.
NEAR_PAIRS = f"""
INSERT INTO {{s}}.sp_pair
SELECT DISTINCT least(x.id, y.id), greatest(x.id, y.id)
FROM {{s}}.sp_dest x
JOIN {{s}}.sp_part g ON g.id = x.id
JOIN {{s}}.sp_part h ON ST_DWithin(h.geo, g.geo, :radius, false) AND h.id <> g.id
JOIN {{s}}.sp_dest y ON y.id = h.id
WHERE (CAST(:countries AS text[]) IS NULL OR x.cc = ANY(:countries)) AND {BATCH.format(col="x.id")}
  AND (y.id > x.id OR NOT (CAST(:countries AS text[]) IS NULL OR y.cc = ANY(:countries)))
  AND (x.keys && y.keys OR x.tokens && y.tokens
       OR (x.keytext <> '' AND y.keytext <> '' AND similarity(x.keytext, y.keytext) >= :trigram)
       OR (x.website = y.website
           AND EXISTS (SELECT 1 FROM {{s}}.sp_web_count w WHERE w.website = x.website AND w.n <= :web_max)))
ON CONFLICT DO NOTHING
"""

REVIEWED = "SELECT destination_a, destination_b, state, evidence->>'child' FROM destination_duplicate_reviews"

SIDES = """
SELECT x.id, d.name, d.alt_names, d.localized_names, x.category, x.subcategory, x.website, x.manual,
       x.has_boundary, x.area, x.name_count, x.full_keys, x.cc
FROM {s}.sp_dest x JOIN destinations d ON d.id = x.id WHERE x.id = ANY(:ids)
"""
SAME_PAIRS = """
SELECT p.id, q.id, p.kind FROM {s}.sp_same p JOIN {s}.sp_same q
  ON q.kind = p.kind AND q.grp = p.grp AND p.id < q.id
WHERE p.n <= :max
"""

# The smallest strictly larger polygon that contains (or nearly touches) the child and is related to it by the
# category rules or a shared specific name token. One parent per child; strict area order rules out cycles.
PARENT = f"""
WITH rule(parent, child) AS (SELECT * FROM unnest(CAST(:parents AS text[]), CAST(:children AS text[])))
INSERT INTO {{s}}.sp_parent
SELECT DISTINCT ON (c.id) c.id, p.id, c.cc,
    CASE WHEN NOT f.inside THEN 'adjacent_name_related' WHEN f.named THEN 'contains_name_related'
         ELSE 'contains' END,
    CASE WHEN f.inside AND f.named AND f.ruled THEN 'MEDIUM' ELSE 'LOW' END,
    '{{{{"contained":' || f.inside || ',"shared_name_token":' || f.named || ',"category_rule":' || f.ruled || '}}}}'
FROM {{s}}.sp_dest c
JOIN destinations cd ON cd.id = c.id
JOIN {{s}}.sp_part g ON g.is_area
    AND g.geom && ST_Expand(cd.location::geometry, :degrees)
    AND ST_DWithin(g.geo, cd.location, :tolerance, false) AND g.id <> c.id
JOIN {{s}}.sp_dest p ON p.id = g.id
CROSS JOIN LATERAL (
    SELECT ST_Intersects(g.geom, cd.location::geometry) AS inside, p.tokens && c.tokens AS named,
        EXISTS (SELECT 1 FROM rule r WHERE r.parent = p.category AND r.child IN (c.category, '*')) AS ruled
) f
WHERE c.status = 'active' AND (CAST(:countries AS text[]) IS NULL OR c.cc = ANY(:countries))
  AND {BATCH.format(col="c.id")}
  AND p.area > coalesce(c.area, 0) AND (f.named OR (f.ruled AND f.inside))
ORDER BY c.id, f.inside DESC, f.named DESC, p.area, p.id
"""

# Facts of one page of assessed destinations.
FACTS = """
SELECT d.id, x.cc, ST_Y(d.location::geometry) AS lat, ST_X(d.location::geometry) AS lon, d.category,
    d.subcategory, d.crowd_contribution_eligible, d.boundary_type, coalesce(d.boundary_flags, '{{}}') AS boundary_flags,
    coalesce(d.boundary_area_m2, ST_Area(d.boundary)) AS area_m2, g.*,
    coalesce((SELECT max(n) FROM {s}.sp_same m WHERE m.id = d.id AND m.kind = 'geometry'), 1) AS dup_geometry_n,
    coalesce((SELECT max(n) FROM {s}.sp_same m WHERE m.id = d.id AND m.kind = 'point'), 1) AS dup_point_n
FROM {s}.sp_geo g JOIN destinations d ON d.id = g.id JOIN {s}.sp_dest x ON x.id = d.id
WHERE CAST(:after AS uuid) IS NULL OR g.id > :after
ORDER BY g.id LIMIT :n
"""
