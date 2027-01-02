"""Derived current-hour lookup for cached BestTime typical weeks (CPU: no JSON decode on the hot path).

Adds `besttime_venues.week_hours smallint[]` (168 cells), maintained by a BEFORE INSERT/UPDATE trigger from the
IMMUTABLE SQL function `besttime_week_hours(week)`. The `week` JSON is kept unchanged: it stays the source of truth
for later prediction and itinerary work.

Cell index = weekday * 24 + local hour (Monday = 0, list order of `week.days`, as `read.week_hour` uses it). Values:
NULL unknown (day without exactly 24 hours, all hours null, or a null hour in an open-24h day); -1 closed in the
typical week; 0..32767 typical busyness (rounded, clamped). The whole array is NULL unless `days` has 7 elements.

Locking (measured on 50,000 rows, docs/backend/performance/BATCH2_2026-12-29.md): ADD COLUMN without a default is a
catalogue-only change; CREATE TRIGGER takes a brief SHARE ROW EXCLUSIVE lock (writes wait, reads do not); the backfill
UPDATE runs after the DDL commits, in committed batches of 2,000 rows, so API reads are not blocked. A STORED generated column was rejected: it rewrites the
table under ACCESS EXCLUSIVE, which blocked reads for about 40 s at 50,000 rows.

Downgrade drops the trigger, the column and the functions; `week` is untouched.
"""

from alembic import op

revision = "0016"
down_revision = "0015"

FUNCTION = """
CREATE OR REPLACE FUNCTION besttime_week_hours(w jsonb) RETURNS smallint[]
LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $fn$
  SELECT CASE WHEN jsonb_typeof(w -> 'days') = 'array' AND jsonb_array_length(w -> 'days') = 7 THEN (
    SELECT array_agg(cell ORDER BY d.ord, h.ord)
    FROM jsonb_array_elements(w -> 'days') WITH ORDINALITY AS d(day, ord)
    CROSS JOIN LATERAL (
      SELECT CASE WHEN jsonb_typeof(d.day -> 'hours') = 'array' AND jsonb_array_length(d.day -> 'hours') = 24
                  THEN d.day -> 'hours' ELSE ('[' || repeat('null,', 23) || 'null]')::jsonb END AS hours,
             coalesce(d.day -> 'open_24h' = 'true'::jsonb, false) AS open_24h
    ) AS i
    CROSS JOIN LATERAL (SELECT bool_or(jsonb_typeof(x) <> 'null') AS usable FROM jsonb_array_elements(i.hours) x) AS u
    CROSS JOIN LATERAL jsonb_array_elements(i.hours) WITH ORDINALITY AS h(v, ord)
    CROSS JOIN LATERAL (SELECT CASE
        WHEN NOT coalesce(u.usable, false) THEN NULL
        WHEN jsonb_typeof(h.v) = 'number' THEN greatest(least(round((h.v #>> '{}')::numeric), 32767), 0)::smallint
        WHEN jsonb_typeof(h.v) = 'null' AND NOT i.open_24h THEN (-1)::smallint
        ELSE NULL END AS cell) AS c)
  END
$fn$
"""

TRIGGER_FUNCTION = """
CREATE OR REPLACE FUNCTION besttime_venues_week_hours() RETURNS trigger LANGUAGE plpgsql AS $fn$
BEGIN
  NEW.week_hours := besttime_week_hours(NEW.week);
  RETURN NEW;
END
$fn$
"""


BACKFILL = """
DO $do$
DECLARE last text := '';
DECLARE upto text;
BEGIN
  LOOP
    SELECT max(venue_id) INTO upto FROM (
      SELECT venue_id FROM besttime_venues WHERE venue_id > last ORDER BY venue_id LIMIT 2000
    ) b;
    EXIT WHEN upto IS NULL;
    UPDATE besttime_venues SET week = week
    WHERE venue_id > last AND venue_id <= upto AND week IS NOT NULL AND week_hours IS NULL;
    last := upto;
    COMMIT;
  END LOOP;
END
$do$
"""


def upgrade() -> None:
    op.execute(FUNCTION)
    op.execute(TRIGGER_FUNCTION)
    # Re-runnable: if a previous run committed the DDL and was interrupted during the backfill (before Alembic stamped
    # the revision), the next upgrade repeats these statements without error and resumes the backfill.
    op.execute("ALTER TABLE besttime_venues ADD COLUMN IF NOT EXISTS week_hours smallint[]")
    op.execute("DROP TRIGGER IF EXISTS besttime_venues_week_hours ON besttime_venues")
    op.execute(
        "CREATE TRIGGER besttime_venues_week_hours BEFORE INSERT OR UPDATE OF week, week_hours ON besttime_venues "
        "FOR EACH ROW EXECUTE FUNCTION besttime_venues_week_hours()"
    )
    # Backfill outside the DDL transaction (which holds ACCESS EXCLUSIVE until it commits), in batches that each commit,
    # so reads are never blocked and each batch holds its row locks only briefly. Re-runnable: rows already filled
    # are skipped. Setting `week = week` fires the trigger.
    with op.get_context().autocommit_block():
        op.execute(BACKFILL)


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS besttime_venues_week_hours ON besttime_venues")
    op.execute("ALTER TABLE besttime_venues DROP COLUMN IF EXISTS week_hours")
    op.execute("DROP FUNCTION IF EXISTS besttime_venues_week_hours()")
    op.execute("DROP FUNCTION IF EXISTS besttime_week_hours(jsonb)")
