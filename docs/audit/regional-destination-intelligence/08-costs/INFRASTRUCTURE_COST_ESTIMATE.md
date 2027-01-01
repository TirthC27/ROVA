# Infrastructure cost estimate (Agent H)

2026-12-31. Nothing was provisioned. Current spend is $0 a month (`docs/backend/INFRASTRUCTURE_COST_POLICY.md` § 8);
production hosting is not chosen (B-07). AWS and Cloudflare prices are the repository's, read 2026-12-25 from official
sources (policy § 13.2) and not re-fetched. ₹ at 93.64 per USD (`BESTTIME_COST_MODEL.md` § 3), before GST. AWS billed in
India normally adds 18 % GST; confirm with the invoicing entity.

## 1. Hosting

| Option (ap-south-1) | USD/month | ₹ ex GST | ₹ incl 18 % | Fits | Source |
|---|---:|---:|---:|---|---|
| Lightsail 8 GB, all-in-one (minimum, with constraints) | 44 | 4,120 | 4,862 | ≤ 1,000 DAU if the on-host benchmark passes | policy § 13.3 |
| `m7g.large` 2 vCPU / 8 GiB, refresh on a temporary instance, with backups (recommended launch) | 56.8 – 57.8 | 5,319 – 5,413 | 6,276 – 6,387 | ≈ 1,000 – 5,000 DAU | `origin/backend/perf-batch2:docs/backend/performance/BATCH2_2026-12-29.md` § 11 |
| `r7g.large` 2 vCPU / 16 GiB, all-in-one | 70.3 – 70.8 | 6,583 – 6,630 | 7,768 – 7,823 | same CPU, more memory | same |
| `m7g.xlarge` 4 vCPU / 16 GiB | ≈ 98 | ≈ 9,166 | ≈ 10,816 | 10,000 DAU | policy § 13.3; BATCH3 § 9 |

Capacity (DOCUMENTED, ROVA record, sandbox measurements, not production): peak load modelled at 5 requests a second at
1,000 DAU and 50 at 10,000; the 8 GiB host reaches about 70 % CPU near 5,000 DAU
(`origin/backend/perf-batch3:docs/backend/performance/BATCH3_2026-12-30.md` § 9). Batch 2 § 12 says 10,000 DAU still
fits 2 vCPU; batch 3 measured a heavier launch mix and says move to 4 vCPU. This report takes batch 3.

Startup credits (AWS Activate) are not assumed. Free-plan credits are time-limited and not for production (policy § 3).

## 2. Database query overhead

| Path | Cost (ROVA sandbox measurements, DOCUMENTED) |
|---|---|
| Cached crowd state | P50 5 – 6 ms, P95 7 – 8 ms at one client |
| Cache-only Quiet Nearby | P50 about 40 – 50 ms, P95 about 150 – 170 ms at one client |
| Quiet Nearby paid path, empty cache | 55 – 104 queries on average, max 122 – 147; seconds of provider latency dominate |
| Launch request mix | API ≈ 12 – 16 ms and PostgreSQL ≈ 26 – 38 ms CPU per request; PostgreSQL saturates first |

Sources: `docs/backend/crowd-intelligence/BENCHMARK_RESULTS.md`; BATCH3 § 8. The demand path adds one counter write per
lookup (about 67,500 a day at 10,000 DAU in the model): negligible. The database cost that grows with users is catalogue
and search reads, not crowd data.

## 3. Background jobs

| Job | Cost |
|---|---|
| Scheduler and worker (crowd aggregate, alerts, purge, BestTime housekeeping) | about 0.17 GB memory on the API host (measured, BATCH3 § 9); rows purged after 7 days |
| Proactive live refresh | off; no cost |
| Scheduled week refresh (proposed) | one provider call per mapped venue per 14 days: a few seconds a day of worker time |
| Weekly venue refresh from OSM | $0 on the all-in-one host, or about $0.64 – 1.13 a month on a temporary instance (policy § 2.2) |
| Ledger storage | about 0.4 KB per call (policy § 14.1): under 3 MB a month at footprint A |

## 4. Images

BestTime supplies no photos and ROVA has no paid photo provider, so **photo retrieval costs no provider money**
(`../07-enrichment/CONTENT_SOURCING_STRATEGY.md`). Founder photography and permissions cost people's time, not infrastructure.

Storage (from `../07-enrichment/PHOTO_REQUIREMENTS.md` § 6: about 0.12 GB for footprint A, 0.24 GB for B, 0.4 GB for 184
destinations; ≤ 3 GB for 1,000 destinations at 3 photos of about 1 MB each with thumbnail). ESTIMATED.

| Delivery option | Storage | Delivery at 10,000 DAU | Note |
|---|---|---|---|
| Cloudflare R2 (founder's preference) | free tier 10 GB, then $0.015 (rising to $0.0185 for new subscriptions from 2027-01-01) per GB-month | egress free; Class B reads free to 10 M a month, then $0.36 per million | $0 expected. Checkout likely needs a card; no account exists |
| Served from the API host's disk (today's default `storage_backend = local`) | on the gp3 volume | about 1.2 TB a month if each daily user loads 20 new thumbnails of 200 KB (ASSUMPTION): ≈ $120 a month of EC2 egress above 100 GB at $0.1093 | Not recommended beyond a pilot. A Lightsail bundle's transfer allowance would absorb it |
| S3 Standard | $0.025 per GB-month | same egress as above | Not chosen |

Android caches images on disk (Coil, 2 % of free space, 10 – 250 MB), so real delivery should be lower. Photo upload,
thumbnailing and editorial hosting are not built (`../07-enrichment/PHOTO_REQUIREMENTS.md` § 6). Offline map packages on
R2: $0 up to 100,000 MAU (policy § 14).

## 5. Monthly totals for launch (footprint A)

| Scenario | Hosting | BestTime | Total USD | Total ₹ ex GST | ₹ incl 18 % on both |
|---|---:|---:|---:|---:|---:|
| Pilot, forecast-only on free credits (founder approval) | 44 – 57 | 0 | 44 – 57 | 4,120 – 5,337 | 4,862 – 6,298 |
| Forecast-only on Basic | 57 | 29 | 86 | 8,053 | 9,503 |
| Live, Pro Venues 50 (if slots allow) | 57 | 96 | 153 | 14,327 | 16,906 |
| Live, Pro Venues 100 | 57 | 119 | 176 | 16,480 | 19,447 |
| Live, Pro Venues 100, 10,000 DAU (4 vCPU) | 98 | 119 | 217 | 20,320 | 23,977 |

One-time or unverified costs not included: Google Play registration, domain name (policy § 7), Play service fees on
sales, developer and content labour.
