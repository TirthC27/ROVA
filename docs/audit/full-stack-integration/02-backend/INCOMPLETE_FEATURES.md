# Incomplete and absent backend features (Agent B)

Snapshot `21b66d148f5c474e3d59be78e90ea65ceed542bf`. Hidden Gems is listed separately at the end and is not counted as incomplete for launch.

## Present but cannot deliver in default live configuration

| Feature | What exists | What is missing | Finding |
|---|---|---|---|
| Current crowd levels | Engine, BestTime integration, operator ingestion, presence | An enabled, funded source | FINDING-1002 |
| Plus crowd predictions | Model, validation, endpoint | History source (legacy observations disabled) | FINDING-1003 |
| Crowd alerts | Subscriptions, evaluation job | A condition source the job reads | FINDING-1005 |
| Community presence display | Aggregation and endpoint | Turned off by default (deliberate) | - |
| Creator programme and referrals | Full flow | Published terms | FINDING-1024 |
| Sign-in, purchases, push | Full flow, tested with fakes | Credentials and deployment | FINDING-1018 |
| Offline maps and terrain | Registration, manifests, signed downloads | Built and registered packages in a live database (operator step) | - |

## Partly implemented

| Feature | Gap | Finding |
|---|---|---|
| Lists: wishlist, my footprints, notifications, creator referrals | Page 2 fails | FINDING-1000 |
| My footprints | Fails after a destination is deactivated | FINDING-1001 |
| Data export | Reward orders, uploads, votes, reactions, flags missing | FINDING-1009 |
| Profile editing | Display name and onboarding flag only | FINDING-1015 |
| Search and filters | No category list, no alternative-name search | FINDING-1026 |
| Notification preferences | `community_activity`, `subscription_updates` have no producer | FINDING-1027 |
| Moderation and support operations | API only; no admin bootstrap, service-key creation or support inbox | FINDING-1017 |
| Media storage | Local disk only | FINDING-1016 |
| Rewards | `bag`, `book`, `hotel` disabled by migration data; fulfilment is manual | - |

## Absent

| Capability named by the brief | Backend state | Intent | Finding |
|---|---|---|---|
| Local Experiences | No route, model or table | Excluded by `ROVA_UI/KIRO_LOCAL.md`; conflicts with the audit brief | FINDING-1025 |
| Community profiles, travel posts, post details | None (footprints are anonymous) | Approved design; blocks the planned profile seeding | FINDING-1015 |
| Comments, likes, follows | None (only `same_experience` and `helpful` reactions) | Same | FINDING-1015 |
| Sharing (share links) | None | No requirement found in the backend documents read | - |
| Search suggestions | No separate endpoint; `/search` with 2+ characters | Unknown | - |
| User-to-user Refer a Friend | Creator referral codes only | Creator programme | FINDING-1024 |
| Itineraries, bookings, group travel, trails | None | Future or excluded scope | - |

## Routes that are intentionally inert or restricted

- `POST /auth/demo`: 404 in live.
- `POST /crowds/observations`: deprecated, 503 by default.
- `GET /crowds/presence`: `display_disabled` by default.
- `/internal/admin/*` (32 operations): no user interface.
- No routes are implemented but left unregistered, and no placeholder routes were found.

## Hidden Gems (deferred, not counted)

`GET /explore/hidden-gems` (Plus), `is_hidden_gem` on destinations and admin curation exist. Population depends on manual admin curation. Notes for consolidation: `.agents/tasks/rova-full-stack-audit/hidden-gems/B.md`.

## Future-architecture note (not a launch defect)

The schema separates authorized observations, contributor aggregates, predictions, presence records and provider cache. It has no record of user travel intent, and verified visits exist only as `footprints.location_verified` (client-asserted position).
