# Plan A adapter: scheduled venue refresh on a temporary EC2 instance

> **NOT DEPLOYED.** Documentation-grade templates. Nothing here has been created in any AWS account, and no AWS
> API was called while writing them. Activate only after **founder approval** and **confirmed AWS credits**
> (docs/backend/INFRASTRUCTURE_COST_POLICY.md § 2 and § 11). Until then the schedule template stays
> `"State": "DISABLED"`.

Plan A runs the same refresh as every other host: `backend/scripts/venue_refresh.sh` (lock, retries, JSON
summary; see `deploy/venue-refresh/README.md`). Only the trigger and the host differ. Plan B runs the same
script from the systemd timer or cron entry in `deploy/venue-refresh/`.

```
EventBridge Scheduler  rova-refresh/rova-venue-refresh-daily
  cron(30 21 * * ? *) UTC = 03:00 IST, flexible window 30 min, retries 2
    └─ universal target arn:aws:scheduler:::aws-sdk:ec2:runInstances  (launch template, pinned version)
         └─ EC2 m7g.large (Graviton, 8 GiB), AL2023 arm64, 60 GB gp3 (encrypted, deleted on termination)
              IMDSv2 only · no SSH key · security group without inbound rules · instance profile below
              user-data.sh: SSM parameters → uv → pinned backend release → venue_refresh.sh (timeout 6 h)
                            → CloudWatch Logs /rova/venue-refresh → shutdown -h now → terminated
```

## Files

| File | Purpose |
|---|---|
| `user-data.sh` | Boot script: one refresh, logs, self-termination, four runtime limits |
| `launch-template.json` | `LaunchTemplateData`: instance type, gp3 60 GB, IMDSv2 required, `InstanceInitiatedShutdownBehavior=terminate`, tags, public IPv4, no key pair |
| `security-group.json` | Rules to create: no inbound; outbound 443 (and 80 if dnf needs it); 5432 only to the database security group |
| `scheduler/venue-refresh-schedule.json` | Daily `CreateSchedule` input (DISABLED) |
| `scheduler/guard-schedule.example.json` | Shape of the per-instance "terminate if still running" one-time schedule that `user-data.sh` creates |
| `iam/instance-role-trust.json`, `iam/instance-policy.json` | Instance role `rova-venue-refresh-instance`: read `/rova/refresh/*` parameters, write the log group, create/delete its own guard schedule, pass only the guard role, terminate only instances tagged `rova:purpose=venue-refresh`, optional `s3:GetObject` for the backend artifact |
| `iam/session-manager-optional-policy.json` | Optional, debugging only: Session Manager instead of SSH |
| `iam/scheduler-role-trust.json`, `iam/scheduler-launch-policy.json` | Role `rova-venue-refresh-scheduler`: `ec2:RunInstances` only through the refresh launch template, tags at launch, pass only the instance role |
| `iam/guard-role-trust.json`, `iam/guard-terminate-policy.json` | Role `rova-refresh-guard`: terminate only refresh instances |

No Terraform or CDK: the repository has no IaC tooling, and plain JSON plus the AWS CLI keeps the adapter
small. Remove the `_comment` keys before passing a file to the CLI.

## Parameters (SSM Parameter Store, standard tier, prefix `/rova/refresh/`)

| Name | Type | Value |
|---|---|---|
| `database-url` | SecureString | `postgresql+asyncpg://rova_ingest:…@<db-host>:5432/rova` with a role that may write only the venue tables. Use TLS when the database is outside the VPC |
| `source-mode` | String | `git` or `s3` |
| `repo-url`, `release-tag`, `release-commit` | String | `git` mode. The tag must resolve to the full commit SHA, or the run stops |
| `git-token` | SecureString, optional | `git` mode with a private repository (`TirthC27/ROVA` is private): a fine-grained token with read-only `contents` on this repository only. Rotate it on expiry |
| `artifact-uri`, `artifact-sha256` | String | `s3` mode: `git archive` of the release tag (containing `backend/`) and its SHA-256. Avoids a GitHub token on the instance; needs a private bucket (new service: § 0 entry) |
| `refresh-args` | String, optional | Extra `venue_refresh.sh` options, for example `--max-extracts 3`. Letters, digits, spaces and `,=_-` only |
| `guard-role-arn` | String, optional | ARN of `rova-refresh-guard`. Enables the external guard schedule |

## Database connectivity (B-07 undecided)

The refresh needs network access to the production PostgreSQL. It writes up to 9.5 GB of UNLOGGED staging
tables and runs several SQL phases on the database server, so the database needs ≥ 10 GB free storage and CPU
headroom at 03:00 IST.

* **Same VPC as RDS or a self-managed database host (recommended):** launch in a *public* subnet of the database
  VPC with a public IPv4 (for Geofabrik, GitHub and PyPI) and no inbound rules. The database accepts 5432 only
  from the `rova-venue-refresh` security group. No NAT gateway: it would cost $0.045/h plus $0.045/GB (US East
  Ohio example), about $37/month for this workload, far more than the refresh itself.
* **Database outside AWS:** TLS (`sslmode=verify-full`) through WireGuard or an SSH tunnel to the database host.
  Never expose 5432 publicly. Traffic from the instance counts as AWS internet egress (100 GB/month free in
  aggregate).

## Cost estimate (prices fetched 2026-12-25, details in the policy § 2.2 and § 13.2)

All-in hourly rate = On-Demand Linux instance + 60 GB gp3 pro rata + one public IPv4 ($0.005/h). EC2 and EBS are
billed per second with a 60-second minimum.

| | ap-south-1 (Mumbai) | us-east-1 |
|---|---:|---:|
| `m7g.large` On-Demand | $0.0583/h | $0.0816/h |
| gp3 60 GB pro rata ($0.0912 / $0.08 per GB-month) | $0.0075/h | $0.0066/h |
| Public IPv4 | $0.005/h | $0.005/h |
| **All-in per instance-hour** | **$0.0708** | **$0.0932** |
| US extract run (≈ 1.5 h on 2 vCPU, estimate) | ≈ $0.11 | ≈ $0.14 |
| India run (≈ 0.5 h, estimate) | ≈ $0.04 | ≈ $0.05 |
| Daily "nothing due" launch (≈ 6 min, estimate) | ≈ $0.01 | ≈ $0.01 |
| **Month at 10 / 20 / 30 instance-hours** | **$0.71 / $1.42 / $2.12** | **$0.93 / $1.86 / $2.80** |
| EventBridge Scheduler (≈ 62 invocations vs 14 M free) | $0 | $0 |
| CloudWatch Logs (a few MB vs 5 GB free) | $0 | $0 |
| SSM Parameter Store standard | $0 | $0 |
| Inbound transfer (≈ 90 GB/month) | $0 | $0 |

The runtime on 2 vCPU is **not measured** (the sandbox has 8 vCPU). Benchmark first (below). With credits,
these amounts are deducted from the credit balance. Without credits they are paid in cash, which needs
founder approval (Plan B option 3).

## Activation (only after founder approval and confirmed credits)

1. Record the approval and the credit amount and expiry in the policy (§ 6, § 11, § 12).
2. Account guardrails: a Paid-plan account (Free plan accounts cannot receive Activate credits); a monthly
   spend limit or billing alarm; MFA on the root user, which is not used for daily work.
3. Choose the region and VPC of the production database (B-07). Create the `rova-venue-refresh` security
   group (`security-group.json`) and the log group `/rova/venue-refresh` with 30-day retention.
4. Create the SSM parameters above.
5. Create the IAM roles and policies (`iam/`, replace `__ACCOUNT_ID__`, `__REGION__` and the other
   placeholders; delete the optional statements you do not use). Check them with the IAM policy simulator.
6. Pin `UV_VERSION` in `user-data.sh` (same uv 0.11 line as `backend/Dockerfile`), then put
   `base64 -w0 user-data.sh` into `UserData` and create the launch template. Note its id and version.
7. **Benchmark** one manual launch from the template (`aws ec2 run-instances --launch-template …`) with
   `refresh-args` set to a single small extract, then one US run. Record the duration, peak RSS, disk and cost
   in the policy (§ 13.1) and choose the instance type (§ 2.1).
8. Create the schedule groups `rova-refresh` and `rova-refresh-guard`, then the daily schedule with
   `"State": "DISABLED"`. Enable it only when steps 1–7 are recorded.
9. After the first scheduled runs, check the `venue_refresh` JSON lines in CloudWatch Logs and the Billing
   console (no leftover volumes or addresses).

## Teardown

1. Disable, then delete the schedule `rova-refresh/rova-venue-refresh-daily` and any remaining
   `rova-refresh-guard/guard-*` schedules, then both schedule groups.
2. Terminate any running instance tagged `rova:purpose=venue-refresh`.
3. Delete the launch template, the three IAM roles and their policies, the `/rova/refresh/*` parameters, the log
   group and the security group.
4. Check the Billing console and EC2 for leftover EBS volumes, snapshots and Elastic IP addresses (none are
   created by this design).
5. Move the refresh to Plan B: install `deploy/venue-refresh/` on the chosen host. The database, schema and
   pipeline do not change.
