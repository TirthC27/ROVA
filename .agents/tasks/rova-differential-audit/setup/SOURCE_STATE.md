# SOURCE_STATE — ROVA_FULL_STACK_DIFFERENTIAL_AUDIT setup

## Refs (after `git fetch origin`, rc=0; no pull/merge)
| Ref | Full SHA | Merged into origin/main (is-ancestor) |
|---|---|---|
| origin/main | 63bcb0e525d6ff1c9c148ea19a058875fc01ead7 | — |
| 63bcb0e parents | 21b66d148f5c474e3d59be78e90ea65ceed542bf, 930211105564307c1bc9c953f22076c7e9d96aa0 | — |
| 21b66d1 (main checkout HEAD, baseline) | 21b66d148f5c474e3d59be78e90ea65ceed542bf | yes (ancestor) |
| 9302111 (android/ui-refresh) | 930211105564307c1bc9c953f22076c7e9d96aa0 | yes (parent of 63bcb0e) |
| #11 origin/fix/sprint4-5-validation-defects | 01591766666ec505863aa6c17e4ec2107327f310 | no |
| #12 origin/docs/backend-architecture-audit | 00106ad21929d070528bd3a50ec598d6e41bb971 | no |
| #13 origin/backend/p0-connection-lifecycle | 2d9e6a3be0fac2ec48547545c4093f94f31e2847 | no |
| #14 origin/backend/perf-batch2 | a3d73203371a510a58e9de069fb4e3c9dd10beea | no |
| #15 origin/backend/perf-batch3 | 68cbe7066c9447a27caf8f0f661b6d67c69d3500 | no |
| origin/snapshot/rova-pre-integration-audit | b9abaf998bfbf47975dfe195301a2f554248bf9d | no |

No drift: origin/main == 63bcb0e; all PR heads match expected. gh is not authenticated, so `gh pr view` was not run; merge status is from git ancestry only.

## Contract and minSdk
| Checkout | contracts/openapi.yaml version | sha256 | minSdk (RovaSdk.MIN) |
|---|---|---|---|
| main 63bcb0e | 0.11.0 | 1c0c4f33d3bc3774329eb31291e5e0519556d92a4af84151f23236aa36a668aa | 33 |
| #11 0159176 | 0.12.0 | 4a1a37e3de9a22bc45e989d48bd36d26bf2ebc75b3bf2d39e87302e362b1a5fc | 26 |
| #13 2d9e6a3 | 0.12.0 | 4a1a37e3de9a22bc45e989d48bd36d26bf2ebc75b3bf2d39e87302e362b1a5fc | 26 |
| #14 a3d7320 | 0.13.0 | a12f1bb127db83cf856459b3a18133a8b310034e6647b3073716ca403c62756d | 26 |
| #15 68cbe70 | 0.14.0 | a7aabd87540275596d8b60636cb31f600ff5d1ebe98bcba6134e1b30fa43cb8b | 26 |
| snapshot b9abaf9 | 0.4.0 | a5662060c22ca77e0d266712fde87499c41cc504872ae7aab5ff5939a226b226 | 33 |

On main, android/contract/CONTRACT_PIN pins version=0.11.0 with sha256=1c0c4f33…a668aa, the same value as the raw-file sha256 above. minSdk source: android/build-logic/convention/src/main/kotlin/com/rova/buildlogic/RovaBuild.kt (`const val MIN`). The PR heads (minSdk 26) predate the minSdk-33 change on main. The contract on the snapshot (0.4.0) is older than the one on main.

## Checkouts
- Audit worktree: /projects/sandbox/ROVA/.worktrees/differential-audit (branch audit/differential-63bcb0e @ 63bcb0e)
- Read-only detached: /projects/sandbox/ROVA/.worktrees/diffaudit-ro-pr11, -pr13, -pr14, -pr15, -snapshot
- Not touched: the main checkout at /projects/sandbox/ROVA (21b66d1) and .worktrees/full-stack-audit

## Tooling
| Tool | Status |
|---|---|
| ANDROID_HOME / ANDROID_SDK_ROOT | both unset |
| sdkmanager, adb | absent |
| android/local.properties | absent (no sdk.dir) |
| JDK | present, OpenJDK 25.0.5.1 |
| kotlinc | absent |
| Gradle wrapper | present (gradlew, gradle 9.6.0) |
| Python | 3.11.15 |
| PostgreSQL (psql/postgres/pg_config) | absent |
| PostGIS | absent (no PostgreSQL install) |
| docker | the binary is a podman shim that reports "docker is not available in this session", so docker is unusable |
| gh | 2.95.0, not authenticated |

Consequence: Android Gradle builds and tests are blocked because there is no SDK. Database runtime checks are blocked because there is no PostgreSQL/PostGIS and no container runtime.

## Commands run (results summarized above)
1. `git fetch origin` → rc 0
2. `git rev-parse origin/main HEAD 63bcb0e 21b66d1 9302111`; `git log -1 --format=%P 63bcb0e`; `git merge-base --is-ancestor 21b66d1 origin/main` → ancestor
3. `git rev-parse origin/<branch>` + `git merge-base --is-ancestor <sha> origin/main` for the 6 branches → all not merged
4. `gh auth status` → not authenticated
5. `git worktree add -b audit/differential-63bcb0e .worktrees/differential-audit 63bcb0e…` → OK
6. `git worktree add --detach .worktrees/diffaudit-ro-{pr11,pr13,pr14,pr15,snapshot} <sha>` → OK (5)
7. `mkdir -p` of the doc and task directories (setup, investigations/A–F, revalidation, review, scratch)
8. `sha256sum contracts/openapi.yaml`, version grep, `grep "const val MIN"` in each checkout
9. Tool presence checks: `command -v`, `--version`, env set/unset tests (no values printed)
