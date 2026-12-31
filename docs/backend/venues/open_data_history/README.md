# ROVA-OpenData export history (development, unpublished)

Manifests and checksum files of local exports that were superseded and deleted. None was published. The data
files can be reproduced only from the database state of their time; the manifests record what each contained.

| Export (`exported_at`) | Rules | Venues (active / inactive) | Places | Data files | Status |
|---|---|---|---:|---:|---|
| 2026-12-25T16:34:43Z | v3 | 1,199,680 (1,199,403 / 277) | 176,142 | 31 | Validated (ok); deleted 2026-12-25 after the v5 export was validated and reproduced |
| 2026-12-25T18:48:03Z | v4 | 1,199,680 (1,199,222 / 458) | 176,142 | 31 | Validated (ok); deleted 2026-12-25, superseded by v5 |
| 2026-12-25T19:46:39Z | v5 | 1,199,680 (1,199,216 / 464) | 176,142 | 31 | **Current**, in `/projects/sandbox/ROVA-OpenData-export/`; validated (ok), FR/GB/SG re-export byte-identical |

Before deletion every data file of each export matched its manifest (bytes and SHA-256) and `SHA256SUMS`
(36 entries each, 0 mismatches). Changes between exports: [../HERITAGE2_AUDIT.md](../HERITAGE2_AUDIT.md).
