# Rotating `ROVA_CONTRIBUTOR_HASH_SECRET`

This secret keys the contributor hashes and event identifiers in `sensitive.venue_presence`,
`sensitive.presence_events` and `sensitive.crowd_observations` (legacy route). A new secret cannot find rows written
under the old one, so rotation deletes all three tables' rows. They are transient (45 minutes to 48 hours). There is
no multi-key support. Published aggregates, consents and accounts are not touched.

## What protects a rotation

`sensitive.contributor_secret_epoch` (migration 0013) holds one fingerprint (an HMAC under the secret) of the secret
in use. The first write on a new database registers it.

| Situation | Behaviour |
|---|---|
| A process writes with a secret that is not registered (old process after rotation, or new secret before the script ran) | 503 `crowd_contributions_not_configured`, nothing written |
| Withdrawal or account deletion on such a process, or with the secret missing | Succeeds and deletes **every** account's transient rows (logged as `contributor_secret_mismatch`) |
| Requests in flight when the script runs | The script waits for them to commit, then deletes their rows |
| Requests arriving while the script runs | They wait for its commit, then get 503 if they hold the old secret |

So one account can never have rows under two secrets, and it is never counted twice.

## Procedure

Run from `backend/` with `ROVA_DATABASE_URL` pointing at the target database and migration 0013 applied. Never put a
secret on a command line, in a ticket or in a log.

1. Generate a new value of at least 32 random bytes directly into the secret store.
2. In a shell that loads `ROVA_CONTRIBUTOR_HASH_SECRET` from the secret store (the **new** value):

       uv run python scripts/rotate_contributor_secret.py --check     # expect "registered secret: differs", exit 1
       uv run python scripts/rotate_contributor_secret.py --confirm   # purge and register, one transaction

3. Restart every API and worker process so it loads the new secret. Until then those processes answer presence
   submissions with 503, which the app retries within its queue expiry. Do this right after step 2: a withdrawal
   served by an old process purges every account's transient rows.

The script may run before or after the new value reaches the running processes. Ingestion fails closed in between.

## Verification

* `--check` prints `registered secret: matches` and exits 0.
* `registered secret: none` (exit 0) means no secret has been registered yet: nothing was written since migration 0013.
* After the restart, one synthetic submission from a test account returns `accepted`. A 503 means that process still
  has another secret.
* The log shows no new `contributor_secret_mismatch` lines.

## Recovery

| Problem | Action |
|---|---|
| The script failed or was interrupted | It is one transaction, so nothing changed. Fix the cause and rerun |
| Ingestion returns 503 after the restart | Run `--check` with the processes' configuration. `differs`: they and the script used different values. Run `--confirm` with the value the processes use |
| The new secret was lost, or the old one must come back | Put the wanted value in the secret store, run `--confirm` again, restart. It purges again |
| Database restored from a backup taken before a rotation | Run `--confirm` with the current secret. This also removes the restored transient rows |
| The secret changed without this procedure | Ingestion is already refused. Run steps 2 and 3 |

## Explicit purge without a new secret

`--confirm` with the current secret deletes all transient contributor records. Devices repopulate presence with their
next heartbeat.

## Tests

`backend/tests/test_presence_privacy.py` covers the procedure with synthetic secrets. It has not been run against a
production deployment, and none exists.
