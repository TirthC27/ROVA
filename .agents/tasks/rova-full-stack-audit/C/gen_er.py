import json, re
from pathlib import Path
WT = Path("/projects/sandbox/ROVA/.worktrees/full-stack-audit")
AUD = WT / "docs/audit/full-stack-integration/03-database"
cat = json.loads(Path("schema_catalog.json").read_text())
inv = json.loads((AUD / "DATABASE_INVENTORY.json").read_text())
ids = {(e["schema"], e["table"]): e["id"] for e in inv["tables"]}
rel = []
for t in cat["tables"]:
    if t["name"] == "alembic_version":
        continue
    cols = {c["name"]: c for c in t["columns"]}
    for c in t["constraints"]:
        if c["type"] != "f":
            continue
        m = re.match(r"FOREIGN KEY \(([^)]*)\) REFERENCES ([\w.]+)\(([^)]*)\)(.*)", c["definition"])
        col, parent, _, tail = m.groups()
        action = re.search(r"ON DELETE (SET NULL|CASCADE|RESTRICT|SET DEFAULT)", tail)
        rel.append((t["schema"], t["name"], col, parent.split(".")[-1], action.group(1) if action else "NO ACTION",
                    all(cols[x.strip()]["nullable"] for x in col.split(","))))
groups = {
    "Identity, consent, support": ["users","auth_identities","auth_sessions","refresh_tokens","used_id_tokens","user_roles","user_preferences","user_consents","support_requests"],
    "Catalogue and geography": ["data_sources","places","destinations","destination_categories","destination_osm_refs","destination_photos","venue_ingestion_runs","timezone_areas"],
    "Community and content": ["footprints","footprint_reactions","footprint_flags","wishlist_items","local_awareness_categories","local_awareness_reports","local_awareness_votes","local_awareness_flags","media_uploads"],
    "Crowd and BestTime": ["crowd_observations","venue_presence","presence_events","contributor_secret_epoch","crowd_source_readings","crowd_aggregates","crowd_conditions","crowd_prediction_models","crowd_predictions","crowd_alert_subscriptions","besttime_venues","besttime_venue_mappings","besttime_usage","besttime_counters","besttime_inflight","besttime_demand_daily","besttime_budget_alerts","besttime_balance_snapshots"],
    "Notifications, maps, platform": ["notifications","notification_preferences","push_tokens","push_deliveries","map_regions","map_packages","map_package_assets","jobs","idempotency_keys","audit_events","service_api_keys","deployment_marker"],
    "Billing, creators, rewards": ["plans","plan_provider_products","purchases","billing_events","entitlements","creator_programme","creator_applications","creators","referral_attributions","points_ledger","creator_reward_eligibility","reward_catalogue","reward_orders","reward_events"],
}
assert sum(map(len, groups.values())) == len(inv["tables"])
out = ["# Entity relationships", "",
  "Generated from the catalog of a freshly migrated database (head `0013`, `TMP/C/schema_catalog.json`, TEST-1500), "
  "so it shows the foreign keys PostgreSQL holds, not the ORM declarations. Snapshot `21b66d1`.", "",
  f"{len(rel)} foreign keys across {len(inv['tables'])} tables. In the diagrams `||--o{{` is one-to-many; the label is the "
  "referencing column and its delete rule. Tables with no foreign key appear only in the list under each diagram.", ""]
for g, names in groups.items():
    out += [f"## {g}", "", "```mermaid", "erDiagram"]
    used = set()
    for s, child, col, parent, act, nullable in rel:
        if child in names:
            out.append(f'    {parent} {"|o" if nullable else "||"}--o{{ {child} : "{col} ({act})"')
            used |= {child, parent}
    out += ["```", ""]
    lone = [n for n in names if n not in used]
    if lone:
        out += ["No foreign key in or out within this group: " + ", ".join(f"`{n}`" for n in lone) + ".", ""]
out += ["## Delete behaviour", "",
  "| Deleted row | Cascades to | Set NULL | Blocks the delete (NO ACTION) |", "|---|---|---|---|"]
for parent in sorted({r[3] for r in rel}):
    by = lambda a: ", ".join(sorted({f"{c}.{col}" for _, c, col, p, act, _n in rel if p == parent and act == a})) or "-"
    out.append(f"| `{parent}` | {by('CASCADE')} | {by('SET NULL')} | {by('NO ACTION')} |")
out += ["", "## Relationships that exist only in code (no foreign key)", "",
 "| Column | Refers to | Note |", "|---|---|---|",
 "| `sensitive.venue_presence.contributor_hash`, `sensitive.crowd_observations.contributor_hash`, `sensitive.presence_events.contributor_hash` | user | Keyed hash by design; purged by `delete_account` (`users/location.py`) |",
 "| `idempotency_keys.scope` | user or service key | Not removed on account deletion (FINDING-1509) |",
 "| `audit_events.actor_id`, `audit_events.target_id` | any | Retained after deletion by design |",
 "| `points_ledger.source_id` | footprint, referral, reward order | Free text |",
 "| `besttime_venue_mappings.candidate_venue_id`, `besttime_usage.provider_venue_id` | `besttime_venues` | Candidate or ledger value |",
 "| `destinations.last_import_run_id`, `destination_osm_refs.last_import_run_id` | `venue_ingestion_runs` | Run number only |",
 "| `reward_events.actor` | user | Admin or owner id |", "",
 "## Integrity rules enforced in the database", "",
 "| Rule | Mechanism |", "|---|---|",
 "| `audit_events`, `points_ledger`, `billing_events` are append-only | `rova_append_only` trigger; bypass only with `SET LOCAL rova.ledger_maintenance='on'` (account deletion, demo reset). Verified rejected without it (TEST-1509) |",
 "| A points reversal negates exactly one entry of the same user | `rova_points_reversal_check` trigger, unique `reverses_entry_id` |",
 "| Active creators do not exceed capacity | `rova_creator_capacity` trigger locking `creator_programme` |",
 "| No self-referral | `rova_referral_check` trigger |",
 "| Community footprints are location verified | `ck_footprints_community_requires_verified` |",
 "| One open creator application per user; one alert per user and destination; one reaction per user, footprint and kind; one vote per user and tip | unique indexes and primary keys |",
 "| Opening hours carry a source | `ck_destinations_hours_provenance` |",
 "| Boundary type, geometry and confidence agree | `ck_destinations_boundary_consistency` |", ""]
(AUD / "ENTITY_RELATIONSHIPS.md").write_text("\n".join(out))
print(len(rel))
