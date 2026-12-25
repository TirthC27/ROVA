---
inclusion: always
---

# ROVA backend rules (mandatory for every sprint)

Authoritative cost and infrastructure policy: `docs/backend/INFRASTRUCTURE_COST_POLICY.md`.
Decision record: ADR-B029 in `docs/ARCHITECTURE_DECISIONS.md`. Do not duplicate the policy here; read it.

## Sprint start
- Read `docs/backend/INFRASTRUCTURE_COST_POLICY.md`, especially § 11 (open founder decisions) and § 6
  (credit expiry dates).
- List every external service the sprint might add. Each one needs a § 0 framework entry first.

## Infrastructure and cost
- Apply the 9-point decision framework (policy § 0) before adding any external service: why needed, can
  existing infrastructure do it, free alternatives, free-tier limits, cost with credits, cost without credits,
  lock-in, migration/fallback, security/reliability/performance.
- No paid infrastructure, account creation or credit application without a recorded founder approval.
- No permanent compute without a written justification. Batch work (venue refresh) runs on demand or on a
  host that already exists.
- Never assume a free tier is unlimited or permanent. Quote the published limit, its source URL and the fetch
  date. Never invent a price: write "not verified (fetch failed on DATE)".
- Approved today: the existing Kiro sandbox only, with no expenses. Do not provision, deploy or call cloud APIs
  unless the founder approves it for that sprint.
- One backend, one schema, one ingestion pipeline and one API contract for both Plan A (AWS credits) and
  Plan B (minimum cost). The only refresh entry point is `backend/scripts/venue_refresh.sh`. Host adapters
  (`deploy/venue-refresh/`, `deploy/aws/`) only start it.

## Sprint end: update the policy
- § 4 new or changed services; § 13.1 actual resource consumption; § 7/§ 8 new one-time and recurring
  expenses; savings (§ 12); scaling needs (§ 9 triggers that fired); § 11 outstanding founder decisions;
  a short § 16 sprint entry.
- Server sizes come from measurements (§ 13.3). Re-derive them when a sprint changes the measured workload.
- Re-verify any price older than 90 days that the sprint relied on.

## Backend execution rules
- Audit before code: read the existing code, docs and ADRs for the area, and record findings before changing
  anything.
- Without founder approval, do not introduce Kubernetes, Kafka, microservices, Elasticsearch, separate
  per-country databases or paid venue/crowd data providers (for example BestTime).
- Prefer the existing stack: FastAPI, PostgreSQL/PostGIS, Redis, the backend job queue, uv, pyosmium.
- Preserve API contracts. Make only additive changes unless a breaking change is approved; update
  `contracts/openapi.yaml`, the hash and the integration matrix.
- Test against real PostGIS (no geometry mocks). Run lint, the contract checks and the migration
  round trip.
- Report measurements honestly: state the environment (the sandbox is not production hardware), give ranges
  over repeated runs, and mark estimates as estimates and missing data as pending.
- Do not describe production as operational until a real, authorized host is configured and tested end to
  end (B-07, B-32).
- Secrets only in environment variables or a secret store. Never in code, logs or commits.
