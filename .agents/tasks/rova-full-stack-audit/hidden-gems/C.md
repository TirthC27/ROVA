# Hidden Gems: database notes (Agent C)

Status: UNDER DEVELOPMENT, INTENTIONALLY DEFERRED (FEAT-011). Nothing here is a finding.

- Storage is one flag, `destinations.is_hidden_gem boolean NOT NULL DEFAULT false`, with partial index
  `ix_destinations_hidden_gem` (`backend/app/domains/discovery/models.py:84`, `:145`).
- Writes: `PATCH /api/v1/internal/admin/destinations/{id}` (`domains/admin/router.py:300`) and the demo seed
  (10 destinations). The OSM and Wikidata importers never set it, so a fresh live catalogue has none.
- Reads: `discovery/service.py:416` (`nearby(hidden_gems_only=True)`, nearest first, no 200 cap on this route) and
  `GET /api/v1/explore/hidden-gems` (`discovery/router.py`, Plus only).
- Not stored: curator, reason, date curated, ordering or editorial text. Curation changes are only in `audit_events`.
- The `hidden_gem` footprint experience tag is separate from the flag and feeds the community `discoveries` sort.
- Content needed later: curated flags per launch area, each with photo and description.
- Harm to launch features from the flag or index: none found in the database layer.
