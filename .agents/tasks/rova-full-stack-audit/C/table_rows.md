| ID | Table | Purpose | Cols | FKs | Unique/Check | Indexes | Sensitivity | Retention |
|---|---|---|---|---|---|---|---|---|
| DB-1500 | `audit_events` | Append-only audit log | 9 | 0 | 0/1 | 3 | user ids | No purge |
| DB-1501 | `auth_identities` | Sign-in identity (Google or demo) | 8 | 1 | 1/1 | 3 | email | Kept until account deletion |
| DB-1502 | `auth_sessions` | Login sessions | 7 | 1 | 0/0 | 3 | device label | Kept until account deletion (revoked rows stay) |
| DB-1503 | `besttime_balance_snapshots` | Provider credit balances | 6 | 0 | 0/0 | 1 | none | No purge |
| DB-1504 | `besttime_budget_alerts` | Budget thresholds announced | 7 | 0 | 1/0 | 2 | none | No purge |
| DB-1505 | `besttime_counters` | Cache hit/miss counters | 8 | 0 | 0/0 | 1 | none | No purge |
| DB-1506 | `besttime_demand_daily` | Demand per destination per day | 3 | 1 | 0/0 | 2 | none | 90 days |
| DB-1507 | `besttime_inflight` | Single-flight markers | 3 | 0 | 0/0 | 1 | none | Expiry purge |
| DB-1508 | `besttime_usage` | Paid-credit ledger | 17 | 1 | 0/4 | 3 | none | No purge (ledger) |
| DB-1509 | `besttime_venue_mappings` | Destination to provider venue | 16 | 2 | 0/2 | 3 | none | With destination |
| DB-1510 | `besttime_venues` | Cached typical week and live reading | 21 | 0 | 0/3 | 2 | provider data | Live 1 day, week 60 days |
| DB-1511 | `billing_events` | Append-only billing ledger | 9 | 1 | 1/0 | 2 | financial | Retained |
| DB-1512 | `creator_applications` | Creator applications | 13 | 2 | 0/3 | 3 | name, email, handles | Kept until account deletion |
| DB-1513 | `creator_programme` | Capacity and terms (singleton) | 4 | 0 | 0/2 | 1 | none | Config |
| DB-1514 | `creator_reward_eligibility` | Creator trip eligibility | 10 | 2 | 1/3 | 2 | none | Kept until account deletion |
| DB-1515 | `creators` | Approved creators and referral code | 7 | 2 | 3/2 | 4 | none | Kept until account deletion |
| DB-1516 | `crowd_aggregates` | Per-window contributor aggregate | 8 | 1 | 1/2 | 3 | aggregate only | 400 days |
| DB-1517 | `crowd_alert_subscriptions` | Crowd alert subscriptions | 7 | 2 | 1/1 | 4 | interest in places | Kept until account deletion or consent revoked |
| DB-1518 | `crowd_conditions` | Current published condition per destination | 12 | 2 | 0/4 | 1 | none | Overwritten |
| DB-1519 | `crowd_prediction_models` | Trained model records | 9 | 1 | 0/1 | 2 | none | No purge |
| DB-1520 | `crowd_predictions` | Hourly predictions | 7 | 2 | 1/0 | 3 | none | No purge |
| DB-1521 | `crowd_source_readings` | Authorized source readings | 9 | 2 | 1/4 | 3 | none | No purge |
| DB-1522 | `data_sources` | Provenance and licences | 14 | 0 | 1/1 | 2 | none | Reference |
| DB-1523 | `deployment_marker` | demo/live stamp | 3 | 0 | 0/2 | 1 | none | Singleton |
| DB-1524 | `destination_categories` | Category, theme, similarity group | 4 | 0 | 0/1 | 1 | none | Reference (41 rows) |
| DB-1525 | `destination_osm_refs` | OSM object to destination identity | 6 | 1 | 0/2 | 2 | none | With destination |
| DB-1526 | `destination_photos` | Licensed photos (external URLs) | 15 | 2 | 1/0 | 3 | author names | With destination |
| DB-1527 | `destinations` | Venue catalogue | 43 | 5 | 1/8 | 7 | none | Soft-deactivated, never deleted by code |
| DB-1528 | `entitlements` | Plus entitlements | 12 | 3 | 2/5 | 5 | none | Kept until account deletion |
| DB-1529 | `footprint_flags` | Footprint reports | 4 | 2 | 0/1 | 1 | reporter id | Kept until account deletion |
| DB-1530 | `footprint_reactions` | Same-experience / helpful | 4 | 2 | 0/1 | 1 | user id | Kept until account deletion |
| DB-1531 | `footprints` | Check-ins and community items | 16 | 3 | 0/4 | 4 | visit history | Until deleted by user |
| DB-1532 | `idempotency_keys` | Replay protection with response body | 9 | 0 | 1/0 | 3 | response bodies | 48 h |
| DB-1533 | `jobs` | Durable job queue | 13 | 0 | 1/1 | 3 | payloads | Succeeded 7 days; dead kept |
| DB-1534 | `local_awareness_categories` | Tip categories | 4 | 0 | 0/0 | 1 | none | Reference (3 rows) |
| DB-1535 | `local_awareness_flags` | Tip reports | 4 | 2 | 0/1 | 1 | reporter id | Kept until account deletion |
| DB-1536 | `local_awareness_reports` | Practical tips | 19 | 5 | 0/2 | 5 | author, snapped location | Expire 30 days (rows stay) |
| DB-1537 | `local_awareness_votes` | Tip votes | 4 | 2 | 0/1 | 1 | user id | Kept until account deletion |
| DB-1538 | `map_package_assets` | Map package files | 8 | 1 | 1/3 | 3 | none | With package |
| DB-1539 | `map_packages` | Versioned offline packages | 18 | 2 | 1/8 | 3 | none | Retired, not deleted |
| DB-1540 | `map_regions` | Offline regions | 11 | 2 | 1/4 | 5 | none | Reference |
| DB-1541 | `media_uploads` | User photo metadata | 13 | 2 | 1/3 | 4 | personal photos | Until account deletion |
| DB-1542 | `notification_preferences` | Push settings and quiet hours | 10 | 1 | 0/0 | 1 | timezone | Kept until account deletion |
| DB-1543 | `notifications` | In-app inbox | 10 | 1 | 1/2 | 4 | message text | No purge |
| DB-1544 | `places` | Cities, districts, regions | 12 | 1 | 1/1 | 5 | none | Reference |
| DB-1545 | `plan_provider_products` | Store SKU mapping (empty until configured) | 5 | 1 | 1/1 | 3 | none | Config |
| DB-1546 | `plans` | Plan catalogue | 14 | 0 | 1/7 | 2 | none | Reference (3 rows) |
| DB-1547 | `points_ledger` | Append-only points | 11 | 2 | 2/3 | 4 | user id | Deleted with account |
| DB-1548 | `purchases` | Verified purchases | 23 | 2 | 1/4 | 4 | purchase tokens | Retained, user unlinked |
| DB-1549 | `push_deliveries` | Push outbox | 9 | 2 | 1/1 | 2 | none | No purge |
| DB-1550 | `push_tokens` | Device push tokens | 8 | 2 | 1/1 | 3 | device token | Kept until account deletion |
| DB-1551 | `referral_attributions` | Creator referrals | 9 | 3 | 2/1 | 4 | user ids | Kept until account deletion |
| DB-1552 | `refresh_tokens` | Hashed refresh tokens | 6 | 1 | 1/0 | 3 | token hashes | 7 days after expiry |
| DB-1553 | `reward_catalogue` | Reward items (no ORM model) | 9 | 0 | 0/5 | 1 | none | Reference (4 rows) |
| DB-1554 | `reward_events` | Reward order history (no ORM model) | 5 | 1 | 0/0 | 1 | actor id | With order |
| DB-1555 | `reward_orders` | Reward redemptions (no ORM model) | 12 | 3 | 2/2 | 3 | shipping address, photos | Kept until account deletion |
| DB-1556 | `service_api_keys` | Hashed service keys | 8 | 1 | 2/0 | 3 | key hashes | Manual |
| DB-1557 | `support_requests` | Support messages | 9 | 1 | 0/2 | 2 | email, free text | Kept after account deletion |
| DB-1558 | `timezone_areas` | IANA timezone polygons | 4 | 0 | 0/0 | 2 | none | Replaced per release |
| DB-1559 | `used_id_tokens` | ID token replay guard | 2 | 0 | 0/0 | 2 | token hashes | Until expiry |
| DB-1560 | `user_consents` | Consent and location authorization | 6 | 1 | 0/1 | 1 | consent state | Kept until account deletion |
| DB-1561 | `user_preferences` | Theme, appearance, locale, units | 6 | 1 | 0/3 | 1 | preferences | Kept until account deletion |
| DB-1562 | `user_roles` | admin / reviewer | 3 | 1 | 0/1 | 1 | roles | Kept until account deletion |
| DB-1563 | `users` | Account | 7 | 0 | 0/2 | 1 | display name | Hard delete on request |
| DB-1564 | `venue_ingestion_runs` | Importer run log | 17 | 0 | 0/2 | 2 | none | No purge |
| DB-1565 | `wishlist_items` | Saved destinations with tombstones | 5 | 2 | 0/0 | 3 | interest in places | Kept until account deletion |
| DB-1566 | `sensitive.contributor_secret_epoch` | Fingerprint of contributor secret | 3 | 0 | 0/1 | 1 | hash | Singleton |
| DB-1567 | `sensitive.crowd_observations` | Raw contributor observations (no coordinates) | 6 | 1 | 1/0 | 4 | keyed hash | 48 h |
| DB-1568 | `sensitive.presence_events` | Processed presence event hashes | 3 | 0 | 0/0 | 3 | keyed hash | 48 h |
| DB-1569 | `sensitive.venue_presence` | Current presence record | 5 | 1 | 0/2 | 3 | pseudonymous location | Expiry purge |
