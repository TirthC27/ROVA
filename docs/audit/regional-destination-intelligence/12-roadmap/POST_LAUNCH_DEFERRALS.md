# Safe to defer until after launch

Agent K. "Safe" means the launch criteria in `SEQUENCE_AND_GATES.md` can pass without the item.

## 1. Geography and content

| Item | Why it can wait | Trigger to revisit |
|---|---|---|
| Wave B (59 destinations) | A has dense alternatives in both regions; B doubles content work | Wave A criteria hold; demand in searches and area choices |
| Wave C (71, of which 11 excursions) | Thin alternatives, season-bound access, field checks | Crowd-coverage and demand evidence; excursion approval |
| Third photo size (500 px), 3 to 5 photos everywhere | One photo per place satisfies every surface but the detail pager | Measured data transfer or gallery demand |
| Cafés, restaurants, neighbourhood food streets | Excluded by import rules | Product decision (P16) |
| Accessibility, parking, entry fee, seasonal fields, user-visible "temporarily closed" | No launch screen shows them; closures use `status = inactive` | A screen or support requests need them |
| Parent and child relationships | Children stay unpublished | Large sites (Kanheri, Pandav Leni) enter scope |

## 2. Crowd intelligence and location

| Item | Why it can wait | Trigger to revisit |
|---|---|---|
| Venue presence display | A venue needs 10 unexpired contributors; illustratively 200 users at one venue at 10 % opt-in and 50 % detection (SIMULATED, rates unknown) | Real adoption and device evidence |
| First-party aggregate history and calibration log | Nothing to validate against until BestTime coverage is known and terms allow storing provider values | T12 results, P20, written terms |
| Direction cues, skipped paid refreshes, predictions | Gates G1 to G8 unmet; the current prediction check scores the model against itself (CI-03) | A passed gate at a named venue |
| Extra geofence recheck, entrance areas, corridor boundaries | Presence is off at launch | Presence returns |
| Footprint polygon verification (T14c) | Only if footprints are not promoted at launch | User rejections inside large parks |
| Travel-time routing | Straight line is acceptable inside one city area; barriers are a short curated list | Cross-water or ghat alternatives are offered |
| Recommendation concentration damping | No crowd data yet | Selection counts show concentration; store no user location |

## 3. Cost and infrastructure

| Item | Why it can wait | Trigger |
|---|---|---|
| Proactive live polling (strategies C and D) | Demand-driven caching saturates near 4,400 credits a month for 54 destinations (ESTIMATED) | Request metrics show hot venues |
| Stale-while-revalidate of live readings | Caching rights unanswered; typical week already covers the wait | Written permission |
| Redis, Kafka, Celery, microservices | PostgreSQL handles the modelled load (under 2 demand writes a second at 10,000 DAU) | Measured load on real hosts |
| Spatial index on `destinations.boundary` | No current query needs it | A point-in-venue query is added |
| Larger host (4 vCPU) | 2 vCPU covers 1,000 to 5,000 DAU in ROVA's sandbox records | Measured CPU on the chosen host |

## 4. Out of scope by instruction

CAMARA, Airtel, Jio, Nokia Network as Code, Aduna, international destinations, new paid crowd providers, AI itineraries,
bookings, visitor redistribution, hardware or CCTV sensing. Hidden Gems is **UNDER DEVELOPMENT — INTENTIONALLY
DEFERRED**.

## 5. Not deferrable

These look optional but block launch: the publication filter (T03), the content import path (T04), Explore listing
destinations (T08), distance labels and same-place suppression (T09a, T09b), honest hours (T07), supported areas (T10),
paid-call protections and limits if BestTime is enabled (T01, T11).
