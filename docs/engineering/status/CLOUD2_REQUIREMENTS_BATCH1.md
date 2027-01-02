# Cloud 2 requirements from backend batch 1

## Move user records after a destination merge (FINDING-1001)

Nothing calls `app.domains.engagement.service.reassign_destination(session, merged_id, survivor_id)` yet. Until
something does, users' footprints and saved places stay on the merged destination's id. They remain readable.

**Call it** after a venue import has committed both the `destination_osm_refs` upsert (`upsert.py`
`write_destinations`) and `deactivate_missing`, and in any curation duplicate merge.

- **Preconditions** (otherwise `ValueError`): the merged destination has `status='inactive'` and
  `inactive_reason='merged'`; the survivor is a different, active destination.
- **Survivor:** Cloud 2 decides it. For OSM merges the recorded link is the `destination_osm_refs` row for the old
  destination's `(osm_type, osm_id)`, when its `destination_id` differs and is active. No such row: do not call.
  The engagement layer never chooses by distance or name.
- **Transaction:** takes an `AsyncSession` or `AsyncConnection`; the caller commits. It is idempotent, so a sweep
  over all inactive `merged` destinations after each run also covers interrupted runs and existing data.
- **Effect:** footprints move; live saves move (one per user and destination); the old id becomes a sync tombstone;
  points are untouched.
- **Not covered:** in a merge chain, pass the final active survivor. Local Awareness posts and other
  non-engagement references are not moved.

**Status on `integration/backend-0.16.0`:** wired. Cloud 2's `upsert.reassign_merged` (from
`rdi-b3c-reassign-integration`, commits 971a645 and e7eecfc) calls `reassign_destination` in the
`deactivate_missing` transaction. Review finding F1 changed the survivor rule above: the `destination_osm_refs` row
comes from staging's de-duplication (equal names within 100 m or inside a polygon), so it is not authoritative. The
survivor is now the primary of a reviewed `duplicate` decision in `destination_duplicate_reviews` for the pair,
followed through further reviewed merges. Without one, nothing moves and the merged destination is served like a
deactivation without a replacement. Local Awareness posts and crowd alert subscriptions stay on the merged id;
responses drop the link and no alert is sent for it.
