# Android user interactions (Agent A)

Static trace at `21b66d1`. "Expected" is what a user would reasonably expect from the control.

Column key:
- **Impl**: `Yes`, `Partial`, `No`.
- **Keeps**: what survives. `N` navigation away and back, `P` process death, `L` logout and login (same account), `D` second device. `-` means nothing to keep. "Server" means N, P, L and D.
- **Silent failure**: `none` means a failure is shown.

No interaction in production code is answered by in-app mock data. The demo flavour talks to a demo backend and simulates billing and location.

## Launch, sign-in, setup

| Interaction (expected) | What happens | Impl | API / repository | Keeps | Silent failure / notes |
|---|---|---|---|---|---|
| Open app (go to my place) | Session restore, gate decides Sign-in, Intro, Setup or Explore | Yes | SessionRepository, `/me`, `/environment` | Tokens N P | Profile read capped at 2 s |
| Continue with Google | ID token, `POST /auth/google` | Yes (needs client ID) | SessionRepository | Server | none |
| Tap Terms / Privacy (read them) | **Nothing** | No | none | - | Dead text, FINDING-502 |
| Demo account (demo) | `POST /auth/demo` | Yes | SessionRepository | Demo | none |
| Intro continue | Marks intro done | Yes | DataStore | N P L | |
| Save name | `PATCH /me` | Yes | ProfileRepository | Server | none |
| Choose theme | Local, then `PATCH /me/preferences` | Partial | Preferences + ProfileRepository | N P L, **not D** | Upload failure ignored; FINDING-518 |
| Allow location | OS prompt | Yes | LocationPermissionController | OS | Server not informed, FINDING-519 |
| Allow notifications | OS prompt | Partial | none | OS | Nothing is ever pushed, FINDING-505 |
| Start exploring / Not now | `PATCH /me {onboarding_completed}` | Yes | ProfileRepository | Server | Failure ignored (5 s) |

## Explore, search, area

| Interaction | What happens | Impl | API / repository | Keeps | Silent failure / notes |
|---|---|---|---|---|---|
| Open Explore (see places near me) | Fetches feed; draws hero and three cards | Partial | `/explore` | VM N | No place cards, FINDING-510 |
| Pull to refresh | Refetch feed and hero | Yes | same | - | |
| Change area / Choose area | Area search | Yes | `/search?type=place` | **Saved area N P L** | Cannot undo, FINDING-500 |
| Search icon, type | Debounced results, auto paging | Yes | `/search` | query N P | No retry, FINDING-529 |
| Pick a destination | Opens detail | Yes | | | |
| Tap hero | Plus: Hidden Gems; else Plus popup | Yes | PlusGate | | Does nothing while entitlement is unknown or offline-expired (by design, caption shown) |
| Local Awareness card | Opens feed | Yes | | | |
| Community Footprints card | Opens feed | Yes | | | |
| Refer a Friend card (get my code) | Opens Creator Program application | **No** | `/creators/me` | - | FINDING-504 |
| Avatar | Profile | Yes | | | |

## Quiet Nearby and crowd

| Interaction | What happens | Impl | API / repository | Keeps | Silent failure / notes |
|---|---|---|---|---|---|
| Open tab | Explore feed, then `/quiet-nearby?fetch=demand` | Yes | CrowdRepository | VM N | FINDING-511, 523, 524 |
| Swipe hero / tap dots | Shows that place's alternatives | Yes | prefetched with `fetch=cache` | N | |
| Pull to refresh / retry | Demand fetch again | Yes | | - | FINDING-524 |
| Navigate | `geo:` intent, Google Maps URL fallback | Yes | none | - | Message if no app |
| Bookmark | Optimistic save, queued sync | Yes | WishlistRepository | Server after sync | Signed out: prompt |
| Bell: "tell me when it becomes quiet" (get notified) | `POST /crowd-alerts` | Partial | CrowdRepository | Server | No push, FINDING-505; consent_required shows a banner only |
| Crowd insights | Sheet: cache read then demand read; community band | Yes | `/crowds/conditions`, `/crowds/presence` | - | Failures keep the old value without notice |
| Today / Tomorrow forecast (Plus) | `/crowds/predictions` | Yes | | day N P | none |
| Tap alternative / favourite | Destination | Yes | | | |
| View on map | Map discovery | Yes | `/destinations` | | FINDING-534 |

## Destination and map

| Interaction | What happens | Impl | API / repository | Keeps | Silent failure / notes |
|---|---|---|---|---|---|
| Open destination | Cached copy, then refresh | Yes | `/destinations/{id}` | cache N P | Stale open status, FINDING-515 |
| Swipe photos, open credit | Original-size images | Yes | Coil | image cache | FINDING-527 |
| Navigate | Server `geo_uri` only | Yes | | - | |
| Bookmark | As above | Yes | | Server | Initial state can be wrong, FINDING-517 |
| Leave footprint | Footprint form | Yes | | | |
| Related place | Destination | Yes | | | |
| Map preview / View on map | Map discovery (12 km, 50 places), crowd poll every 300 s | Yes | `/destinations`, `/crowds/conditions` | - | |

## Local Awareness

| Interaction | What happens | Impl | API | Keeps | Silent failure / notes |
|---|---|---|---|---|---|
| Filter category | Refetch | Yes | `/local-awareness` | N | |
| Upvote / downvote (toggle) | Optimistic, rollback | Yes | vote PUT/DELETE | Server | |
| Post tip | Consent, fix (500 m), sticker or photo, `POST` | Yes | `/local-awareness`, `/media` | Server; **draft N only** | FINDING-503, 532, 533 |
| Open tip | From loaded or cached lists | Partial | none | | FINDING-526 |
| Report | `POST .../flags` | Yes | | Server | |
| Delete own | `DELETE` | Yes | | Server | |

## Community Footprints and rewards

| Interaction | What happens | Impl | API | Keeps | Silent failure / notes |
|---|---|---|---|---|---|
| Sort, scroll | Paged feed | Yes | `/footprints/community` | N | No refresh, FINDING-521 |
| Same experience / Helpful | Optimistic, rollback | Yes | reactions | Server | |
| Report a footprint (flag abuse) | **No control** | No | declared, unused | - | FINDING-539 |
| Leave a footprint | Choose place within 2 km or preset, tags, 100-char review, sticker or photo, share | Yes | `POST /footprints` | Server; **draft N only** | Needs fix of 200 m or better |
| My footprints: edit / delete | `PATCH`, `DELETE` | Yes | | Server | |
| Points wallet | Balance, ledger | Yes | `/creators/rewards` | Server | |
| Redeem reward (Plus, bag, photo book, stay) | Order with idempotency key | Yes | rewards catalogue/orders | Server | Pending key lost on process death |

## Saved, profile, settings, privacy, inbox, support

| Interaction | What happens | Impl | API | Keeps | Silent failure / notes |
|---|---|---|---|---|---|
| Saved list: filter, remove, undo | Room first, sync | Yes | wishlist | Server | No crowd shown, FINDING-516 |
| Edit profile name | `PATCH /me` | Yes | | Server | |
| Change profile photo | No control | No | none | - | Contract has no photo |
| Sign out | `POST /auth/logout`, wipe user data | Yes | | Theme, onboarding, **saved area** and offline maps stay | |
| Theme / appearance | As setup | Partial | | not D | FINDING-518 |
| Location settings | Opens system app page | Yes | | OS | FINDING-519 |
| Replay intro | Intro again | Yes | DataStore | | |
| Consent switches | `PUT /me/consents/{purpose}` | Yes | | Server | Placeholder version, FINDING-503 |
| Revoke contribution | Device stop first, server retried later | Yes | location-authorization | Server | Pending state shown |
| Venue visit detection | Disclosure (18+), permissions, monitoring | Yes | location-authorization, geofences, presence | Server | |
| Export my data, share | `GET /me/export` | Yes | | - | |
| Delete account | Confirm, `POST /me/delete`, local wipe | Yes | | - | |
| Inbox: open item | Mark read, follow `rova://` link | Yes | notifications | Server | "Link unavailable" when none |
| Mark all read | `POST read-all` | Yes | | Server | |
| Notification toggles | `PATCH preferences` | Partial | | Server | Push has no effect |
| Help topic (read answer) | **Nothing** | No | `/support/contact` | - | Titles only |
| Send support request | `POST /support` | Yes | | Server; draft N P | |
| Contact / agency email | Mail intent | Yes (if configured) | | - | |

## Offline maps, Plus, creator

| Interaction | What happens | Impl | API | Keeps | Silent failure / notes |
|---|---|---|---|---|---|
| Download region (signed in) | Manifest, WorkManager download, checksum | Yes | maps | Files N P L | |
| Pause, resume, cancel, delete | Local | Yes | | | |
| Offline search and route preview | On-device package data | Yes | none | | Labelled as preview without turn guidance |
| 3D button | "Unavailable" for Plus | No | | | FINDING-506 |
| Buy monthly / Trip Pass | Live: not configured; demo: simulated | No (live) | `/plans`, `/billing/verify` | | FINDING-507 |
| Restore purchases | Live: not available | No (live) | | | |
| Manage subscription | Play deep link | Yes | entitlements | Server | |
| Apply to creator programme | `POST applications` | Yes | | Server; draft N P | Blocked until terms published |
| Copy / share referral code (creators) | Clipboard, share sheet | Yes | | | |
| Enter a referral code | **No control** | No | unused | - | FINDING-504 |
