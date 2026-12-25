# Cloudflare R2 as ROVA object storage: compatibility and cost evaluation

**Status:** evaluation only, 2026-12-25. Nothing was provisioned, no Cloudflare account or credentials were used,
and no request was sent to R2. The founder prefers R2 "subject to cost and compatibility validation"; this file is
that validation. Blocker B-07 (object storage provider) stays open until the founder gives the approvals in § 10.
`INFRASTRUCTURE_COST_POLICY.md` is not edited here; the end of § 10 lists what a later step should merge into it.

**Result in short.** The existing S3 presigner (`backend/app/core/storage.py`) produces R2-valid presigned GET URLs
for `ROVA_S3_REGION=auto` and the R2 endpoint, with no code change. A new standalone test checks this against an
independent SigV4 implementation (16 tests pass). Map delivery on R2 costs **$0/month at every MAU level up to
100,000** under both download assumptions, because egress is free and the operation counts stay inside the free
tier. S3 `ap-south-1` would cost about $96–418/month in egress at 100,000 MAU. Two configuration traps and one
missing guard were found (§ 4, F1–F4); all four were fixed on 2026-12-25 with regression tests. Real-bucket behaviour (Range, expiry, latency from India) is documented but not
measured.

---

## 1. Sources (all fetched 2026-12-25)

| Topic | URL | Page date | Facts used |
|---|---|---|---|
| R2 pricing | https://developers.cloudflare.com/r2/pricing/ | modified 2026-12-15 | Standard $0.0185/GB-month for subscriptions started on or after 2027-01-01 ($0.015 before; existing subscriptions move on 2027-03-15); Class A $4.50/M; Class B $0.36/M; egress free; free tier 10 GB-month, 1 M Class A, 10 M Class B per month (Standard only); usage rounded up to the next unit; `GetObject`/`HeadObject` are Class B; `PutObject`, `CreateMultipartUpload`, `UploadPart`, `CompleteMultipartUpload`, `ListObjects` are Class A; `DeleteObject` free; failed-auth requests (401, 403 `SignatureDoesNotMatch`/`ExpiredRequest`) not charged |
| S3 API compatibility | https://developers.cloudflare.com/r2/api/s3/api/ | modified 2026-11-10 | Endpoint `https://<ACCOUNT_ID>.r2.cloudflarestorage.com`; region `auto`, with an empty value and `us-east-1` aliased to `auto`; `GetObject` supports `Range` and conditional headers; `HeadObject` supported; `PutObject` system metadata (Content-Type, Cache-Control, Content-Disposition, Content-Encoding, Content-MD5); multipart upload operations supported; checksum table (CRC64NVME full-object; CRC32/CRC32C/SHA1/SHA256 composite only); no ACLs, no object tagging, no SSE-KMS |
| Presigned URLs | https://developers.cloudflare.com/r2/api/s3/presigned-urls/ | modified 2026-11-12 | GET, HEAD, PUT, DELETE (no POST); expiry 1 s to 7 days (604,800 s); generated locally with SigV4, no call to R2; AWS CLI output form `https://<ACCOUNT_ID>.r2.cloudflarestorage.com/my-bucket/image.png?X-Amz-Algorithm=…` (path-style); SDK form `https://my-bucket.<ACCOUNT_ID>.r2.cloudflarestorage.com/…` (virtual-hosted); **presigned URLs work only on the S3 API domain, not on custom domains** |
| Tokens / auth | https://developers.cloudflare.com/r2/api/s3/tokens/ | modified 2026-12-23 | R2 must be purchased (subscription) before a token can be created; permissions Admin R/W, Admin R, Object R/W, Object R; Object permissions can be scoped to specific buckets; secret shown once; jurisdiction endpoints `<ACCOUNT_ID>.eu.…`, `.fedramp.…`, `.us.…`; rotation by creating a second token, moving clients, then revoking |
| Limits | https://developers.cloudflare.com/r2/platform/limits/ | modified 2026-12-15 | Object up to 4.995 TiB; single-part upload up to 4.995 GiB; 10,000 parts; key length 1,024 bytes; 1 write/s per key; 100 Gbps per account download; `r2.dev` URLs rate-limited, not for production |
| Public buckets / custom domains | https://developers.cloudflare.com/r2/buckets/public-buckets/ | modified 2026-12-19 | Buckets are private by default; custom domain (zone in the same account) enables Cloudflare cache, WAF, Access; `r2.dev` for development only |
| Data location | https://developers.cloudflare.com/r2/reference/data-location/ | modified 2026-12-08 | Automatic placement near the creating request; location hints `wnam`, `enam`, `weur`, `eeur`, `apac`, `oc` are best effort, honoured only at first creation of a bucket name; jurisdictions `eu`, `fedramp`, `us` only; jurisdiction cannot be changed after creation |
| CORS | https://developers.cloudflare.com/r2/buckets/cors/ | modified 2026-12-08 | CORS needed only for browser requests; expired presigned URLs return 403 `ExpiredRequest` without CORS headers |
| Get started | https://developers.cloudflare.com/r2/get-started/ | modified 2026-11-12 | An R2 subscription is added through a dashboard checkout flow; "free to get started" with included monthly usage |
| R2 payment method (community, not official docs) | https://community.cloudflare.com/t/r2-free-tier-is-a-payment-method-required-on-the-free-plan/987997 and https://community.cloudflare.com/t/if-i-want-to-use-cloudflare-r2-i-have-to-link-a-payment-method-i-suggest-not-doin/887578 (found by web search) | forum posts | A payment method is required to activate R2 even when usage stays in the free tier. **Not stated on an official page**; treat as likely and confirm at checkout |
| AWS S3 pricing page | https://aws.amazon.com/s3/pricing/ | — | First 100 GB/month to the internet free, aggregated across all AWS services and Regions; inbound free. Per-region prices are rendered by script and were not in the fetched text |
| AWS Price List API, data transfer, Mumbai | https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AWSDataTransfer/current/ap-south-1/index.json | publication 2026-12-16 | `APS3-DataTransfer-Out-Bytes` to the internet: **$0.1093/GB** for the first 10 TB beyond the global free tier, $0.085 next 40 TB, $0.082 next 100 TB, $0.080 above 150 TB |
| AWS Price List API, S3, Mumbai | https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonS3/current/ap-south-1/index.json | publication 2026-12-14 | S3 Standard $0.025/GB-month (first 50 TB); PUT/COPY/POST/LIST $0.005 per 1,000; GET and other $0.0004 per 1,000 |

Note: every fetched `developers.cloudflare.com` page starts with a front-matter block addressed to "agents" that
advertises a site search endpoint. It is site metadata, not an instruction from the founder; it was used once for a
search (no results) and otherwise ignored.

## 2. What ROVA stores and how the code uses object storage

| Data | Where it lives today | Would go to R2? | Code path |
|---|---|---|---|
| Offline map packages (PMTiles 2D, PMTiles terrain, style JSON, `glyphs.zip`, `sprites.zip`, optional `routes.tsv`, `relief.geojson`) | Local disk under `ROVA_LOCAL_STORAGE_DIR` | **Yes**, the main use | Manifest: `backend/app/domains/maps/router.py` `_manifest` (L173–235) calls `signed_download` per asset (L197). Presigner: `backend/app/core/storage.py` `s3_presign` (L85–131), `signed_download` (L134–140) |
| User photo uploads (`media/**`) | Local disk only | No (S3 storage for media is **not implemented**: `app/domains/media/service.py` and `router.py` use `local_path` only) | — |
| Venue catalogue | PostgreSQL, served by the API | No | — |
| Open data (ODbL) dumps | GitHub Releases in `ROVA-OpenData` (`docs/backend/venues/OPEN_DATA_EXPORT.md`) | No | — |
| Database backups (`pg_dump -Fc`, measured 1,605 MB and 1,788,073,872 bytes for the venue tables) | Not automated off-host yet | Optional, later (§ 7) | No backup upload code exists |

**Uploads are not done by ROVA code.** `app/domains/maps/packaging.py` (`build_and_register`, L147–260) writes
assets to local storage only (L157) and registers them with sizes and SHA-256 computed from the local files. With
`ROVA_STORAGE_BACKEND=s3` the admin endpoint `POST /internal/admin/maps/packages` requires `size_bytes` and
`sha256` for each asset (`backend/app/domains/admin/router.py` L623–633) because the API cannot read the bucket.
So publishing to R2 is: build locally → upload `maps/**` with an S3 tool under the same keys → register (or run the
build against the production database). There is no multipart or PUT code in ROVA to test.

When `ROVA_STORAGE_BACKEND=s3`, `GET /api/v1/maps/files/{token}` returns 404 (`maps/router.py` L280), so all map
bytes come from the bucket.

## 3. Compatibility matrix

| Feature | ROVA usage | R2 support | Verified how |
|---|---|---|---|
| Endpoint `https://<account_id>.r2.cloudflarestorage.com` | `ROVA_S3_ENDPOINT_URL`; `s3_presign` uses only scheme + host of the endpoint (L101, L108–109) | Documented endpoint | Doc (S3 API, tokens). Unit test: host equals `<account>.r2.cloudflarestorage.com`; trailing slash gives an identical URL |
| Region `auto` in the SigV4 scope | `ROVA_S3_REGION` goes into the credential scope and signing key; any non-empty string is accepted, no AWS region list | `auto`; `us-east-1` and empty alias to `auto` | Doc. Unit test: `auto` and `us-east-1` both verify; scope `…/auto/s3/aws4_request`. An empty region is **not** usable in ROVA (`s3_presign` raises `object_storage_not_configured`), so set `auto` |
| Addressing | Path-style `/<bucket>/<key>` unless the endpoint host starts with `<bucket>.` (L110) | Path-style (AWS CLI example) and virtual-hosted (SDK examples) both shown | Doc. Unit test: path-style URL equals the reference byte for byte; virtual-hosted endpoint gives `/<key>` and verifies; `eu` jurisdiction endpoint verifies |
| Query-auth presigned GET | `X-Amz-Algorithm`, `Credential`, `Date`, `Expires`, `SignedHeaders=host`, `Signature`; nothing else | Supported (GET, HEAD, PUT, DELETE) | Doc. Unit test: exact parameter set and encoding (`%2F` in Credential); server-style verifier recomputes the signature from the URL; tampered key/expiry/bucket or a wrong secret fails |
| Unsigned payload | Canonical request ends with `UNSIGNED-PAYLOAD`; no `X-Amz-Content-Sha256` query parameter (SigV4 default for query auth) | R2's own example URL carries `X-Amz-Content-Sha256=UNSIGNED-PAYLOAD` explicitly; omitting it is standard SigV4 | Unit test (reference signer validated against the AWS documented vector). **Not tested against a real R2 bucket** |
| `X-Amz-Expires` | `ROVA_DOWNLOAD_URL_TTL_SECONDS`, default 3600 | 1 s to 604,800 s | Doc. Unit test: default 3600 is in range. Settings validation rejects values outside 1–604,800 (F2, fixed) |
| Range GET (ADR-B010 resume) | Android sends `Range: bytes=<offset>-` and `Accept-Encoding: identity`, expects 206 with matching `Content-Range`, restarts on 200 (`android/core/maps/.../offline/PackageDownloader.kt` L271–318) | `GetObject` Range supported | Doc. Unit test: only `host` is signed, so Range, Accept-Encoding and User-Agent cannot break the signature. 206 behaviour on R2 **not measured** |
| Expired URL handling | Android treats 401/403/410 as expired and re-fetches the manifest (L319) | Expired presigned URL returns 403 `ExpiredRequest`; not billed | Doc (CORS page, pricing FAQ) + code reading |
| HEAD | Not used by ROVA (API or Android) | Supported; a HEAD needs its own HEAD-signed URL | Doc |
| Response overrides (`response-content-type`, `response-content-disposition`) | Not used. Local backend sets a filename; S3 path relies on stored object metadata | Not listed on the compatibility page | Code reading. Set `Content-Type` at upload (§ 6) |
| Checksums | ROVA verifies SHA-256 on device from the manifest; does not use ETag or `x-amz-checksum-*` | CRC64NVME full-object; others composite only | Doc + code reading. Uploader default checksums: verify on the first upload (§ 6) |
| Multipart upload | None in ROVA code. Map files are ≤ 13 MiB; a 1.8 GB backup is below the 4.995 GiB single-part limit, though S3 tools switch to multipart automatically | Supported | Doc |
| CORS | Android (native OkHttp) does not need CORS. No website reads from the bucket. Open data is on GitHub | Configurable per bucket | Doc. Add a GET/HEAD rule only if a browser ever fetches presigned URLs (§ 6) |
| Authorization header | Android maps client sends only `User-Agent` (`android/core/maps/.../network/MapsHttp.kt`) | A request must not carry both query auth and an `Authorization` header (S3 behaviour; R2 behaviour not documented) | Code reading. Risk if the maps client is later built on the shared authenticated client (TODO in `MapsHttp.kt`) |
| Custom domain for downloads | Not used | Presigned URLs work only on `*.r2.cloudflarestorage.com` | Doc. Manifest URLs will show the Cloudflare account ID; no Cloudflare cache in front of presigned GETs |

## 4. Test result and code findings

**Test:** `backend/tests/test_storage_r2_compat.py` (292 lines). Needs no database, network or credentials.

```bash
cd backend
export UV_CACHE_DIR=/projects/sandbox/.runtime/uv-cache   # sandbox only
uv run python -m pytest -p no:cacheprovider tests/test_storage_r2_compat.py --noconftest
```

`--noconftest` is required: `tests/conftest.py` has autouse fixtures that connect to PostgreSQL. The file also runs
inside the normal suite (it restores `get_settings` and environment variables after itself).

Result on 2026-12-25: **16 passed in 0.34 s**. `ruff check` and `ruff format` clean. After the F1–F4 fixes below
the same command gives **27 passed in 0.30 s** (16 original + 11 regression cases).

What the test does:

1. Implements SigV4 query signing from the AWS specification with its own RFC 3986 encoder and canonical request
   builder (no code shared with `storage.py`), and checks it against the AWS documented presigned GET vector
   (`examplebucket/test.txt`, signature `aeeed9bb…f604d404`).
2. Compares `s3_presign` output for an R2 endpoint, bucket `rova-maps`, key `maps/goa/v1/basemap.pmtiles`,
   region `auto`, 3600 s, fixed time, to the reference URL byte for byte, plus a pinned signature.
3. Asserts the URL layout: `https://<account>.r2.cloudflarestorage.com/<bucket>/<key>?` with exactly the six
   `X-Amz-*` parameters, as in the R2 docs' AWS CLI example.
4. Verifies every URL with a server-style check that rebuilds the canonical request from the URL alone. Changing the
   key, bucket or expiry, or using a wrong secret, fails the check.
5. Covers `us-east-1` alias, `eu` jurisdiction endpoint, virtual-hosted endpoint, trailing slash, every key shape
   that `validate_key` allows, the 7-day limit for the default TTL, and `signed_download` driven by the documented
   `ROVA_*` environment variables through `Settings`.

**Findings in the existing code.** Found by the evaluation; **all four fixed on 2026-12-25** in
`backend/app/core/config.py` and `backend/app/core/storage.py`. No API contract change (`contracts/openapi.yaml`
stays 0.6.0; `/internal/admin/diagnostics` returns a free-form object and `/readyz` is not in the schema).

| # | Finding | Effect | Suggested fix |
|---|---|---|---|
| F1 | `ROVA_S3_ACCESS_KEY_ID` / `ROVA_S3_SECRET_ACCESS_KEY` are read with `os.environ.get` (`storage.py` L97–98), not through `Settings`. Values in a `backend/.env` file are therefore **ignored**, while the non-secret `ROVA_S3_*` values from the same file are used. Reproduced in the sandbox: `.env` with all six values → `storage_backend=s3`, `region=auto`, then `object_storage_not_configured` | Manifests return 503 if credentials are only in `.env`. Docker Compose `env_file:` and systemd `EnvironmentFile=` export real environment variables, so those deployments work | Add `s3_access_key_id` / `s3_secret_access_key: SecretStr` to `Settings`, or document "process environment only" |
| F2 | No upper bound on `download_url_ttl_seconds` | A value above 604,800 yields URLs that R2 rejects (S3 has the same 7-day limit) | `Field(3600, ge=60, le=604800)` |
| F3 | `missing_dependencies()` (`config.py` ≈ L191) checks `ROVA_DOWNLOAD_SIGNING_KEY` for maps but not `ROVA_S3_*` when `storage_backend=s3` | Diagnostics look healthy while manifests fail | Add `need("maps", …)` checks for bucket, endpoint, region and both keys when the backend is `s3` |
| F4 | With `ROVA_S3_REGION=auto` and no `ROVA_S3_ENDPOINT_URL`, the fallback endpoint becomes `https://<bucket>.s3.auto.amazonaws.com` | Wrong host | Always set the endpoint for R2 (§ 5) |

| # | Status | Fix | Regression tests (`backend/tests/test_storage_r2_compat.py`) |
|---|---|---|---|
| F1 | **Fixed** | `Settings.s3_access_key_id` / `s3_secret_access_key` (`SecretStr`, env names unchanged: `ROVA_S3_ACCESS_KEY_ID`, `ROVA_S3_SECRET_ACCESS_KEY`); `s3_presign` reads them from `Settings`, `os.environ` is no longer used. `.env`, process environment and secret stores now behave the same; the secrets are masked in `repr(Settings)` | `test_f1_s3_credentials_in_env_file_are_used`, `test_f1_s3_credentials_are_secret_values` |
| F2 | **Fixed** | `download_url_ttl_seconds: int = Field(3600, ge=1, le=604_800)`: a value above 604,800 s (or below 1 s) fails settings validation at start-up | `test_f2_download_ttl_outside_presign_limit_is_rejected` (0, 604,801, 6,048,000; init value and env var), `test_f2_download_ttl_at_presign_limit_is_accepted` |
| F3 | **Fixed** | With `ROVA_STORAGE_BACKEND=s3`, `missing_dependencies()` adds to the existing `maps` group (shown under `missing_configuration` by `GET /internal/admin/diagnostics`): `ROVA_S3_BUCKET`, `ROVA_S3_REGION`, `ROVA_S3_ACCESS_KEY_ID`, `ROVA_S3_SECRET_ACCESS_KEY`, and `ROVA_S3_ENDPOINT_URL` unless it can be derived (AWS S3 with bucket + region). Nothing is added for the `local` backend. `/readyz` is unchanged (it reports DB readiness only, as before) | `test_f3_diagnostics_list_missing_s3_settings` |
| F4 | **Fixed** | Settings validation rejects `ROVA_S3_REGION=auto` (any case) without a non-empty `ROVA_S3_ENDPOINT_URL`. `s3_presign` derives the AWS endpoint only for non-`auto` regions, so explicit arguments cannot produce an `s3.auto.amazonaws.com` host either (`503 object_storage_not_configured`) | `test_f4_region_auto_requires_explicit_endpoint` (`auto`, `AUTO`, ` auto `; unset and blank endpoint), `test_f4_presign_never_builds_amazonaws_host_for_region_auto` |

## 5. Required configuration (no secrets)

API host (process environment, secret store or `backend/.env`; F1 fixed):

| Variable | Value | Notes |
|---|---|---|
| `ROVA_STORAGE_BACKEND` | `s3` | Disables `/maps/files/{token}` |
| `ROVA_S3_ENDPOINT_URL` | `https://<ACCOUNT_ID>.r2.cloudflarestorage.com` | Bare origin, no path. For an EU-jurisdiction bucket: `https://<ACCOUNT_ID>.eu.r2.cloudflarestorage.com` |
| `ROVA_S3_REGION` | `auto` | Required by `s3_presign`; must not be empty. `auto` requires `ROVA_S3_ENDPOINT_URL` (validation error otherwise, F4) |
| `ROVA_S3_BUCKET` | e.g. `rova-maps-prod` | Private bucket, public access off, `r2.dev` off |
| `ROVA_S3_ACCESS_KEY_ID` | Access Key ID of an R2 API token | Secret store only |
| `ROVA_S3_SECRET_ACCESS_KEY` | Secret Access Key of the same token | Secret store only. If the token is created through the Cloudflare API, this is the SHA-256 hex of the token value (tokens page) |
| `ROVA_DOWNLOAD_URL_TTL_SECONDS` | `3600` (keep) | 1–604,800; enforced at settings validation (F2) |

Tokens (least privilege; follows `CREDENTIALS_SETUP.md` § 5, which asks for a read-only API key):

* **API token:** Account API token, permission **Object Read only**, scoped to the one bucket. Presigning a GET
  needs no write permission.
* **Publisher token:** a separate **Object Read & Write** token scoped to the same bucket, held only by the operator
  or machine that uploads packages (and backups, if § 7 is adopted). Never on the API host.

Bucket: location hint **`apac`** at creation (honoured only the first time a name is created). No jurisdiction,
unless the founder's DPDP review asks for one (§ 8).

## 6. Upload procedure notes (for the operator, not code)

* Upload with any S3 tool (`aws s3 cp --endpoint-url …`, `rclone`) or Wrangler. Keep keys identical to local
  storage (`maps/<slug>/v<N>/…`, `maps/_shared/<commit>/…`).
* Set `Content-Type` per asset as registered (`application/vnd.pmtiles`, `application/json`, `application/zip`,
  `text/tab-separated-values`, `application/geo+json`). Do **not** set `Content-Encoding` (Android sends
  `Accept-Encoding: identity` and computes byte offsets on the stored bytes).
* Recent AWS CLI v2 / SDK releases add default upload checksums. R2 lists CRC32/CRC32C/SHA-256 as composite-only.
  If the first upload fails with a checksum error, set `request_checksum_calculation = when_required` in the AWS
  profile. ROVA's integrity check is the SHA-256 in the manifest, verified on device.
* After upload, compare `size_bytes` / `sha256` with the registered values before publishing the package.
* CORS: none for Android. If a browser ever downloads presigned URLs, add a rule with `AllowedMethods: GET, HEAD`,
  `AllowedHeaders: Range`, `ExposeHeaders: Content-Range, Content-Length, ETag`, and the exact site origin.

## 7. Cost model

### 7.1 Assumptions

* Measured sizes (`MAPS_PIPELINE.md`, Protomaps build 20261216): full-Goa 2D 13.0 MiB; districts 3.7–8.3 MiB;
  shared assets 6.12 MiB (styles 0.13 + glyphs 5.9 + sprites 0.09). Terrain is **measured**, not TBD: 3.5–9.5 MiB
  per region (Goa 9.5 MiB). A full-Goa 2D download with shared assets is 19.1 MiB.
* **Base scenario:** 10 MiB of map downloads per MAU per month (the assumption already used in
  `INFRASTRUCTURE_COST_POLICY.md` § 14), 7 GETs per package download, 0.5 package downloads per MAU → 3.5 Class B
  operations per MAU.
* **High scenario:** two full-Goa 2D downloads per MAU per month (updates, reinstalls, a second device) plus Plus
  terrain for 20 % of MAU: 40.1 MiB per MAU. Clients that download in 1 MiB Range chunks (like
  `scripts/verify_offline_download.py`) → 1 GET per MiB → 40 Class B operations per MAU. Android itself uses one
  GET per asset and Range only to resume, so this is an upper bound.
* Presigning makes no request to R2. Manifests are served by the API. Upload operations (≈ 20 PUTs per map
  release, ≈ 20 multipart operations per 1.8 GB backup) are far below 1 M Class A per month.
* GB treated as GiB (2^30 bytes), which slightly overstates usage. Prices exclude tax.
* S3 egress: the 100 GB/month free allowance is shared with every other AWS service on the account (for example the
  API's own responses if it runs on AWS). The table gives S3 the full 100 GB, which favours S3.

### 7.2 Map delivery per month

| MAU | Scenario | Egress | Class B / GET ops | **R2** (storage in free tier) | **S3 ap-south-1** egress | S3 GET | S3 total (excl. storage) |
|---:|---|---:|---:|---:|---:|---:|---:|
| 100 | base | 1.0 GiB | 350 | **$0** | $0 | $0.00 | **$0** |
| 1,000 | base | 9.8 GiB | 3,500 | **$0** | $0 | $0.00 | **$0** |
| 10,000 | base | 97.7 GiB | 35,000 | **$0** | $0 (97.7 of 100 GB free used) | $0.01 | **≈ $0.01** |
| 100,000 | base | 977 GiB | 350,000 | **$0** | 877 GB × $0.1093 = $95.81 | $0.14 | **≈ $96** |
| 100 | high | 3.9 GiB | 4,014 | **$0** | $0 | $0.00 | **$0** |
| 1,000 | high | 39 GiB | 40,140 | **$0** | $0 | $0.02 | **≈ $0.02** |
| 10,000 | high | 392 GiB | 401,400 | **$0** | 292 GB × $0.1093 = $31.91 | $0.16 | **≈ $32** |
| 100,000 | high | 3,920 GiB | 4.01 M | **$0** | 3,820 GB × $0.1093 = $417.52 | $1.61 | **≈ $419** |

R2 Class B leaves the free tier at 10 M operations per month: ≈ 2.9 M MAU in the base scenario, ≈ 250,000 MAU in
the high scenario. Beyond that each additional million GETs costs $0.36 (for example 1 M MAU in the high scenario:
40 M ops → 30 M billable → $10.80/month).

### 7.3 Storage per month

| Content | Size | R2 | S3 ap-south-1 ($0.025/GB-month) |
|---|---:|---:|---:|
| Goa map set (state + 3 districts, 2D + terrain, shared assets), 2 versions kept | 0.12 GB | $0 (free tier) | $0.003 |
| + 4 weekly backups × 1.79 GB | 7.3 GB | $0 (free tier) | $0.18 |
| + 11 backups (7 daily + 4 weekly) × 1.79 GB | 19.8 GB | 10 GB billable × $0.0185 = **$0.19** (rounded up to whole GB-months) | $0.49 |
| Each further 10 GB (for example more states; India-wide package sizes are **not measured**) | +10 GB | +$0.185 | +$0.25 |

Storage is not the deciding cost on either provider. Egress is.

### 7.4 Online map traffic (not in today's design)

ROVA does not serve online tiles from object storage; the live online style is a separate `rova.maps.styleUrl`.
If it ever served PMTiles Range reads straight from R2, every tile fetch would be a Class B operation. Example:
10,000 daily users × 200 tile reads × 30 days = 60 M ops → 50 M billable → $18/month on R2 (S3 would add egress).
That case calls for a public custom domain with Cloudflare cache, which presigned URLs cannot use.

## 8. Latency, data location, DPDP

* **Latency from India: not measured.** Presigned downloads go to the S3 API endpoint, not through Cloudflare's
  cache. The bucket's physical region follows the location hint (`apac`, best effort) or the creating request's
  location. Cloudflare does not publish which APAC facility is used. S3 `ap-south-1` is in Mumbai. For 4–20 MiB
  offline packages, throughput on Indian mobile networks matters more than first-byte latency; measure it after the
  bucket exists (§ 10, step 4).
* **Data location:** R2 jurisdictions are `eu`, `fedramp` and `us` only; there is no India jurisdiction. Location
  hints are not a residency guarantee.
* **DPDP Act (flag only, no legal conclusion):** map packages are OpenStreetMap / Copernicus derived and contain no
  personal data. Full database backups and user photos would contain personal data; if they are ever stored on R2
  (or S3), the founder should get advice on cross-border storage under the DPDP Act first, and backups should be
  encrypted client-side before upload in any case.

## 9. Risks, lock-in and fallback

| Risk | Rating | Mitigation |
|---|---|---|
| Real-bucket behaviour differs from docs (Range 206, `UNSIGNED-PAYLOAD` without the explicit parameter, 403 on expiry) | Low | One acceptance run after the bucket exists (§ 10, step 4) |
| Payment method needed even at $0 | Likely (community answers; not on an official page) | Founder approval § 10; set usage alerts. The fetched pages describe no hard spending cap |
| Storage price change (2027-01-01) | Low | Already in the figures; storage stays in the free tier for maps |
| Account ID visible in every download URL (presigned URLs cannot use custom domains) | Low | Not a credential; the bucket stays private |
| Future maps client adds an `Authorization` header | Medium | Keep the maps OkHttp client free of auth interceptors (TODO in `MapsHttp.kt`) |
| Credentials only in `backend/.env` (F1) | Closed | Fixed 2026-12-25: credentials are read through `Settings`; diagnostics list missing `ROVA_S3_*` (F3) |
| Lock-in | Low | ROVA uses only presigned GET via standard SigV4. Switching to AWS S3, MinIO or another S3-compatible store changes **only** `ROVA_S3_ENDPOINT_URL`, `ROVA_S3_REGION`, `ROVA_S3_BUCKET` and the two key variables, plus a one-time copy of `maps/**` (any S3 tool for R2 → S3; Cloudflare Super Slurper or Sippy for S3 → R2). Already-issued URLs expire within 1 hour; installed packages on devices are unaffected. Rollback to the local backend: `ROVA_STORAGE_BACKEND=local` |

## 10. Recommendation and founder approvals

**Recommendation: adopt Cloudflare R2 for offline map packages** (B-07 storage part, B-10 hosting). It is
compatible with the existing code without changes, costs $0 for map delivery up to at least 100,000 MAU under the
stated assumptions, and avoids $32–419/month of S3 egress at 10,000–100,000 MAU. Keep user photos on the API host
(S3 media is not implemented). Decide backups separately after the DPDP question.

Founder approvals needed, in order:

1. **Cloudflare account** owned by ROVA (founder's email, 2FA on), and acceptance of Cloudflare's terms.
2. **R2 subscription checkout with a payment method on file.** Official docs require an R2 subscription before any
   token can be created; community answers say a payment method is required even when usage stays in the free tier.
   Expected charge at current volumes: $0/month. Spending above the free tier needs a separate approval per
   `INFRASTRUCTURE_COST_POLICY.md` § 0.
3. **One private bucket** (for example `rova-maps-prod`) with location hint `apac`, no public access, and two
   bucket-scoped tokens (§ 5). The founder or an authorized operator creates the tokens and stores the secrets in
   the production secret store; agents never see them.
4. **Acceptance run** after the above (operator task): upload the Goa set, run
   `scripts/verify_offline_download.py` against an API configured for R2, and record Range 206 behaviour,
   expiry 403, and download throughput from an Indian mobile network.
5. Database backups on R2: **not allowed for now** (founder 2026-12-25). No production database backup is uploaded
   to R2 until the privacy (DPDP) and storage-location requirements in § 8 have been reviewed.

### Items for the cost-policy merge step

* § 13.2 data transfer row: ap-south-1 internet egress is now verified at **$0.1093/GB** (first 10 TB beyond the
  global 100 GB), AWS Price List API publication 2026-12-16. § 14's "S3: ≈ 900 GB billed" at 100,000 MAU ≈ $96/month.
* § 5 / § 11: R2 activation needs a subscription checkout and, per community answers, a payment method even at $0.
* `DATA_PROVIDERS.md` cost example uses $0.015/GB-month for R2; new subscriptions from 2027-01-01 pay $0.0185.
* Findings F1–F4 (§ 4): fixed 2026-12-25, nothing left for the backlog.
