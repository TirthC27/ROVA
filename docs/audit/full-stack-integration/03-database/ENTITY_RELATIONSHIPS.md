# Entity relationships

Generated from the catalog of a freshly migrated database (head `0013`, `TMP/C/schema_catalog.json`, TEST-1500), so it shows the foreign keys PostgreSQL holds, not the ORM declarations. Snapshot `21b66d1`.

86 foreign keys across 70 tables. In the diagrams `||--o{` is one-to-many; the label is the referencing column and its delete rule. Tables with no foreign key appear only in the list under each diagram.

## Identity, consent, support

```mermaid
erDiagram
    users ||--o{ auth_identities : "user_id (CASCADE)"
    users ||--o{ auth_sessions : "user_id (CASCADE)"
    auth_sessions ||--o{ refresh_tokens : "session_id (CASCADE)"
    users |o--o{ support_requests : "user_id (SET NULL)"
    users ||--o{ user_consents : "user_id (CASCADE)"
    users ||--o{ user_preferences : "user_id (CASCADE)"
    users ||--o{ user_roles : "user_id (CASCADE)"
```

No foreign key in or out within this group: `used_id_tokens`.

## Catalogue and geography

```mermaid
erDiagram
    destinations ||--o{ destination_osm_refs : "destination_id (CASCADE)"
    destinations ||--o{ destination_photos : "destination_id (CASCADE)"
    data_sources ||--o{ destination_photos : "source_id (NO ACTION)"
    destination_categories ||--o{ destinations : "category (NO ACTION)"
    data_sources |o--o{ destinations : "description_source_id (NO ACTION)"
    data_sources |o--o{ destinations : "hours_source_id (NO ACTION)"
    places |o--o{ destinations : "place_id (SET NULL)"
    data_sources ||--o{ destinations : "source_id (NO ACTION)"
    data_sources ||--o{ places : "source_id (NO ACTION)"
```

No foreign key in or out within this group: `venue_ingestion_runs`, `timezone_areas`.

## Community and content

```mermaid
erDiagram
    footprints ||--o{ footprint_flags : "footprint_id (CASCADE)"
    users ||--o{ footprint_flags : "user_id (CASCADE)"
    footprints ||--o{ footprint_reactions : "footprint_id (CASCADE)"
    users ||--o{ footprint_reactions : "user_id (CASCADE)"
    destinations ||--o{ footprints : "destination_id (CASCADE)"
    media_uploads |o--o{ footprints : "photo_upload_id (SET NULL)"
    users ||--o{ footprints : "user_id (CASCADE)"
    local_awareness_reports ||--o{ local_awareness_flags : "report_id (CASCADE)"
    users ||--o{ local_awareness_flags : "user_id (CASCADE)"
    users ||--o{ local_awareness_reports : "author_user_id (CASCADE)"
    local_awareness_categories ||--o{ local_awareness_reports : "category (NO ACTION)"
    destinations |o--o{ local_awareness_reports : "destination_id (SET NULL)"
    media_uploads |o--o{ local_awareness_reports : "photo_upload_id (SET NULL)"
    places |o--o{ local_awareness_reports : "place_id (SET NULL)"
    local_awareness_reports ||--o{ local_awareness_votes : "report_id (CASCADE)"
    users ||--o{ local_awareness_votes : "user_id (CASCADE)"
    users ||--o{ media_uploads : "owner_user_id (CASCADE)"
    users |o--o{ media_uploads : "reviewer_user_id (SET NULL)"
    destinations ||--o{ wishlist_items : "destination_id (CASCADE)"
    users ||--o{ wishlist_items : "user_id (CASCADE)"
```

## Crowd and BestTime

```mermaid
erDiagram
    destinations ||--o{ besttime_demand_daily : "destination_id (CASCADE)"
    destinations |o--o{ besttime_usage : "destination_id (SET NULL)"
    besttime_venues |o--o{ besttime_venue_mappings : "besttime_venue_id (SET NULL)"
    destinations ||--o{ besttime_venue_mappings : "destination_id (CASCADE)"
    destinations ||--o{ crowd_aggregates : "destination_id (CASCADE)"
    destinations ||--o{ crowd_alert_subscriptions : "destination_id (CASCADE)"
    users ||--o{ crowd_alert_subscriptions : "user_id (CASCADE)"
    destinations ||--o{ crowd_conditions : "destination_id (CASCADE)"
    data_sources |o--o{ crowd_conditions : "source_id (NO ACTION)"
    destinations ||--o{ crowd_prediction_models : "destination_id (CASCADE)"
    destinations ||--o{ crowd_predictions : "destination_id (CASCADE)"
    crowd_prediction_models ||--o{ crowd_predictions : "model_id (CASCADE)"
    destinations ||--o{ crowd_source_readings : "destination_id (CASCADE)"
    data_sources ||--o{ crowd_source_readings : "source_id (NO ACTION)"
    destinations ||--o{ crowd_observations : "destination_id (CASCADE)"
    destinations ||--o{ venue_presence : "destination_id (CASCADE)"
```

No foreign key in or out within this group: `presence_events`, `contributor_secret_epoch`, `besttime_counters`, `besttime_inflight`, `besttime_budget_alerts`, `besttime_balance_snapshots`.

## Notifications, maps, platform

```mermaid
erDiagram
    map_packages ||--o{ map_package_assets : "package_id (CASCADE)"
    data_sources ||--o{ map_packages : "data_source_id (NO ACTION)"
    map_regions ||--o{ map_packages : "region_id (CASCADE)"
    data_sources |o--o{ map_regions : "boundary_source_id (NO ACTION)"
    places |o--o{ map_regions : "place_id (SET NULL)"
    users ||--o{ notification_preferences : "user_id (CASCADE)"
    users ||--o{ notifications : "user_id (CASCADE)"
    notifications ||--o{ push_deliveries : "notification_id (CASCADE)"
    push_tokens ||--o{ push_deliveries : "push_token_id (CASCADE)"
    auth_sessions |o--o{ push_tokens : "session_id (SET NULL)"
    users ||--o{ push_tokens : "user_id (CASCADE)"
    data_sources |o--o{ service_api_keys : "data_source_id (SET NULL)"
```

No foreign key in or out within this group: `jobs`, `idempotency_keys`, `audit_events`, `deployment_marker`.

## Billing, creators, rewards

```mermaid
erDiagram
    purchases |o--o{ billing_events : "purchase_id (SET NULL)"
    users |o--o{ creator_applications : "reviewer_user_id (SET NULL)"
    users ||--o{ creator_applications : "user_id (CASCADE)"
    creators ||--o{ creator_reward_eligibility : "creator_id (CASCADE)"
    users |o--o{ creator_reward_eligibility : "reviewer_user_id (SET NULL)"
    creator_applications ||--o{ creators : "application_id (NO ACTION)"
    users ||--o{ creators : "user_id (CASCADE)"
    creators |o--o{ entitlements : "creator_id (CASCADE)"
    purchases |o--o{ entitlements : "purchase_id (SET NULL)"
    users ||--o{ entitlements : "user_id (CASCADE)"
    plans ||--o{ plan_provider_products : "plan_id (CASCADE)"
    points_ledger |o--o{ points_ledger : "reverses_entry_id (NO ACTION)"
    users ||--o{ points_ledger : "user_id (CASCADE)"
    plans ||--o{ purchases : "plan_id (NO ACTION)"
    users |o--o{ purchases : "user_id (SET NULL)"
    purchases |o--o{ referral_attributions : "converting_purchase_id (SET NULL)"
    creators ||--o{ referral_attributions : "creator_id (CASCADE)"
    users ||--o{ referral_attributions : "referred_user_id (CASCADE)"
    reward_orders ||--o{ reward_events : "order_id (CASCADE)"
    reward_catalogue ||--o{ reward_orders : "code (NO ACTION)"
    entitlements |o--o{ reward_orders : "entitlement_id (SET NULL)"
    users ||--o{ reward_orders : "user_id (CASCADE)"
```

No foreign key in or out within this group: `creator_programme`.

## Delete behaviour

| Deleted row | Cascades to | Set NULL | Blocks the delete (NO ACTION) |
|---|---|---|---|
| `auth_sessions` | refresh_tokens.session_id | push_tokens.session_id | - |
| `besttime_venues` | - | besttime_venue_mappings.besttime_venue_id | - |
| `creator_applications` | - | - | creators.application_id |
| `creators` | creator_reward_eligibility.creator_id, entitlements.creator_id, referral_attributions.creator_id | - | - |
| `crowd_prediction_models` | crowd_predictions.model_id | - | - |
| `data_sources` | - | service_api_keys.data_source_id | crowd_conditions.source_id, crowd_source_readings.source_id, destination_photos.source_id, destinations.description_source_id, destinations.hours_source_id, destinations.source_id, map_packages.data_source_id, map_regions.boundary_source_id, places.source_id |
| `destination_categories` | - | - | destinations.category |
| `destinations` | besttime_demand_daily.destination_id, besttime_venue_mappings.destination_id, crowd_aggregates.destination_id, crowd_alert_subscriptions.destination_id, crowd_conditions.destination_id, crowd_observations.destination_id, crowd_prediction_models.destination_id, crowd_predictions.destination_id, crowd_source_readings.destination_id, destination_osm_refs.destination_id, destination_photos.destination_id, footprints.destination_id, venue_presence.destination_id, wishlist_items.destination_id | besttime_usage.destination_id, local_awareness_reports.destination_id | - |
| `entitlements` | - | reward_orders.entitlement_id | - |
| `footprints` | footprint_flags.footprint_id, footprint_reactions.footprint_id | - | - |
| `local_awareness_categories` | - | - | local_awareness_reports.category |
| `local_awareness_reports` | local_awareness_flags.report_id, local_awareness_votes.report_id | - | - |
| `map_packages` | map_package_assets.package_id | - | - |
| `map_regions` | map_packages.region_id | - | - |
| `media_uploads` | - | footprints.photo_upload_id, local_awareness_reports.photo_upload_id | - |
| `notifications` | push_deliveries.notification_id | - | - |
| `places` | - | destinations.place_id, local_awareness_reports.place_id, map_regions.place_id | - |
| `plans` | plan_provider_products.plan_id | - | purchases.plan_id |
| `points_ledger` | - | - | points_ledger.reverses_entry_id |
| `purchases` | - | billing_events.purchase_id, entitlements.purchase_id, referral_attributions.converting_purchase_id | - |
| `push_tokens` | push_deliveries.push_token_id | - | - |
| `reward_catalogue` | - | - | reward_orders.code |
| `reward_orders` | reward_events.order_id | - | - |
| `users` | auth_identities.user_id, auth_sessions.user_id, creator_applications.user_id, creators.user_id, crowd_alert_subscriptions.user_id, entitlements.user_id, footprint_flags.user_id, footprint_reactions.user_id, footprints.user_id, local_awareness_flags.user_id, local_awareness_reports.author_user_id, local_awareness_votes.user_id, media_uploads.owner_user_id, notification_preferences.user_id, notifications.user_id, points_ledger.user_id, push_tokens.user_id, referral_attributions.referred_user_id, reward_orders.user_id, user_consents.user_id, user_preferences.user_id, user_roles.user_id, wishlist_items.user_id | creator_applications.reviewer_user_id, creator_reward_eligibility.reviewer_user_id, media_uploads.reviewer_user_id, purchases.user_id, support_requests.user_id | - |

## Relationships that exist only in code (no foreign key)

| Column | Refers to | Note |
|---|---|---|
| `sensitive.venue_presence.contributor_hash`, `sensitive.crowd_observations.contributor_hash`, `sensitive.presence_events.contributor_hash` | user | Keyed hash by design; purged by `delete_account` (`users/location.py`) |
| `idempotency_keys.scope` | user or service key | Not removed on account deletion (FINDING-1509) |
| `audit_events.actor_id`, `audit_events.target_id` | any | Retained after deletion by design |
| `points_ledger.source_id` | footprint, referral, reward order | Free text |
| `besttime_venue_mappings.candidate_venue_id`, `besttime_usage.provider_venue_id` | `besttime_venues` | Candidate or ledger value |
| `destinations.last_import_run_id`, `destination_osm_refs.last_import_run_id` | `venue_ingestion_runs` | Run number only |
| `reward_events.actor` | user | Admin or owner id |

## Integrity rules enforced in the database

| Rule | Mechanism |
|---|---|
| `audit_events`, `points_ledger`, `billing_events` are append-only | `rova_append_only` trigger; bypass only with `SET LOCAL rova.ledger_maintenance='on'` (account deletion, demo reset). Verified rejected without it (TEST-1509) |
| A points reversal negates exactly one entry of the same user | `rova_points_reversal_check` trigger, unique `reverses_entry_id` |
| Active creators do not exceed capacity | `rova_creator_capacity` trigger locking `creator_programme` |
| No self-referral | `rova_referral_check` trigger |
| Community footprints are location verified | `ck_footprints_community_requires_verified` |
| One open creator application per user; one alert per user and destination; one reaction per user, footprint and kind; one vote per user and tip | unique indexes and primary keys |
| Opening hours carry a source | `ck_destinations_hours_provenance` |
| Boundary type, geometry and confidence agree | `ck_destinations_boundary_consistency` |
