#!/usr/bin/env python3
"""Sprint 4.5 Stage I helpers: synthetic accounts, database and provider snapshots, post-workload integrity checks.

Runs against the disposable harness only (loopback API, isolated database `rova_s45`). Stdlib only.
Tokens are written to the run directory with mode 0600 and are never printed.

  accounts  Create one synthetic account per planned user (harness test sign-in, then the product's Google sign-in
            route and location authorization with the current disclosure). Output: {label, token, refresh}.
  snapshot  Row counts for every table, the BestTime ledger totals and the mock provider call log, as flat numbers.
  integrity Canonical fingerprint, synthetic identities left, presence rows, open BestTime reservations.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

API = "/api/v1"
DISCLOSURE = "sprint45-location-v1"
SUB_PREFIX = "sprint45-"
PG_PORT = int(os.environ.get("ROVA_PG_PORT", "55432"))
EXPECTED_FINGERPRINT = "d952245c2342e4a173266f41e727d8aa"  # results/db_state.json, venue_id_fingerprint
EXPECTED_ACTIVE_VENUES = 1199311


def _post(
    url: str, body: dict | None, token: str | None = None, method: str = "POST", source: str | None = None
) -> tuple[int, dict]:
    headers = {"Accept": "application/json", "Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    if source:
        headers["X-Forwarded-For"] = source  # E-06: one address per synthetic user behind a trusted proxy
    req = urllib.request.Request(url, data=json.dumps(body or {}).encode(), method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310 - loopback only, checked by caller
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, json.loads(exc.read() or b"{}")
        except ValueError:
            return exc.code, {}


def _loopback(base: str) -> None:
    from urllib.parse import urlsplit

    if urlsplit(base).hostname not in ("127.0.0.1", "localhost"):
        raise SystemExit("refused: not a loopback base URL")


def _source(label: str) -> str:
    from synthetic_traffic import _synthetic_address

    return _synthetic_address(label)


def cmd_accounts(a: argparse.Namespace) -> int:
    _loopback(a.base_url)
    base = a.base_url.rstrip("/")
    plan = json.loads(Path(a.plan).read_text(encoding="utf-8"))
    labels = [u["label"] for u in plan["users"]]
    out, failed = [], Counter()
    for label in labels:
        source = _source(label) if getattr(a, "spread_sources", False) else None
        status, body = _post(f"{base}/__test__/id_token", {"sub": SUB_PREFIX + label}, source=source)
        if status != 200:
            failed[f"id_token:{status}"] += 1
            continue
        status, body = _post(f"{base}{API}/auth/google", {"id_token": body["id_token"]}, source=source)
        if status != 200:
            failed[f"sign_in:{status}"] += 1
            continue
        token = body["access_token"]
        status, _ = _post(
            f"{base}{API}/me/location-authorization",
            {"granted": True, "disclosure_version": DISCLOSURE, "age_18_or_over": True},
            token,
            method="PUT",
            source=source,
        )
        if status != 200:
            failed[f"authorize:{status}"] += 1
            continue
        out.append({"label": label, "token": token, "refresh": body["refresh_token"]})
    Path(a.out).write_text(json.dumps(out), encoding="utf-8")
    os.chmod(a.out, 0o600)
    print(json.dumps({"created": len(out), "planned": len(labels), "failed": dict(failed)}))
    return 0 if len(out) == len(labels) else 1


def _psql_rows(db: str, sql: str) -> list[list[str]]:
    env = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "LANG")}
    env["PGOPTIONS"] = "-c default_transaction_read_only=on"  # snapshots never write
    res = subprocess.run(
        [
            "psql",
            "-h",
            "127.0.0.1",
            "-p",
            str(PG_PORT),
            "-U",
            "rova",
            "-d",
            db,
            "-X",
            "-A",
            "-t",
            "-F",
            "\t",
            "-v",
            "ON_ERROR_STOP=1",
            "-c",
            sql,
        ],
        capture_output=True,
        text=True,
        env=env,
    )
    if res.returncode != 0:
        raise SystemExit(f"psql failed: {res.stderr.strip()[:300]}")
    return [line.split("\t") for line in res.stdout.splitlines() if line]


def _table_counts(db: str) -> dict[str, int]:
    names = _psql_rows(
        db, "select schemaname||'.'||tablename from pg_tables where schemaname in ('public','sensitive') order by 1"
    )
    union = " union all ".join(f"select '{n[0]}', count(*) from {n[0]}" for n in names)
    return {k: int(v) for k, v in _psql_rows(db, union)}


def _provider_calls(url: str | None) -> dict[str, int]:
    if not url:
        return {}
    _loopback(url)
    status, body = _post(url.rstrip("/") + "/__control__", {})
    if status != 200:
        raise SystemExit(f"provider control answered {status}")
    return dict(Counter(c["op"] for c in body.get("calls", [])))


def cmd_snapshot(a: argparse.Namespace) -> int:
    flat: dict[str, float] = {}
    for table, n in _table_counts(a.db).items():
        flat[f"table.{table}"] = n
    for status, n, reserved, charged in _psql_rows(
        a.db,
        "select status, count(*), coalesce(sum(reserved_credits),0), coalesce(sum(charged_credits),0) "
        "from besttime_usage group by status",
    ):
        flat[f"usage.status.{status}.rows"] = int(n)
        flat[f"usage.status.{status}.reserved_credits"] = int(reserved)
        flat[f"usage.status.{status}.charged_credits"] = int(charged)
    for bucket, op, n, charged in _psql_rows(
        a.db,
        "select bucket, operation, count(*), coalesce(sum(charged_credits),0) from besttime_usage "
        "where status = 'completed' group by bucket, operation",
    ):
        flat[f"usage.bucket.{bucket}.{op}.rows"] = int(n)
        flat[f"usage.bucket.{bucket}.{op}.charged_credits"] = int(charged)
    for op, hits, misses, dedup, blocked_budget, blocked_cooldown, blocked_circuit in _psql_rows(
        a.db,
        "select operation, coalesce(sum(cache_hits),0), coalesce(sum(cache_misses),0), coalesce(sum(deduplicated),0), "
        "coalesce(sum(blocked_budget),0), coalesce(sum(blocked_cooldown),0), coalesce(sum(blocked_circuit),0) "
        "from besttime_counters group by operation",
    ):
        flat[f"counters.{op}.cache_hits"] = int(hits)
        flat[f"counters.{op}.cache_misses"] = int(misses)
        flat[f"counters.{op}.deduplicated"] = int(dedup)
        flat[f"counters.{op}.blocked_budget"] = int(blocked_budget)
        flat[f"counters.{op}.blocked_cooldown"] = int(blocked_cooldown)
        flat[f"counters.{op}.blocked_circuit"] = int(blocked_circuit)
    for op, n in _provider_calls(a.provider_url).items():
        flat[f"provider.calls.{op}"] = n
    Path(a.out).write_text(json.dumps(dict(sorted(flat.items())), indent=0), encoding="utf-8")
    print(json.dumps({"keys": len(flat), "out": a.out}))
    return 0


def cmd_integrity(a: argparse.Namespace) -> int:
    fp = _psql_rows(
        a.db, "select md5(string_agg(id::text, ',' ORDER BY id)), count(*) from destinations where status = 'active'"
    )[0]
    synthetic = _psql_rows(a.db, f"select count(*) from auth_identities where subject like '{SUB_PREFIX}%'")[0][0]
    presence = _psql_rows(a.db, "select count(*), count(distinct destination_id) from sensitive.venue_presence")[0]
    presence_events = _psql_rows(a.db, "select count(*) from sensitive.presence_events")[0][0]
    open_usage = _psql_rows(a.db, "select count(*) from besttime_usage where status = 'reserved'")[0][0]
    k5 = _psql_rows(
        a.db,
        "select count(*) from (select destination_id from sensitive.venue_presence "
        "where expires_at > now() group by destination_id having count(*) >= 5) s",
    )[0][0]
    active = _psql_rows(a.db, "select count(*) from sensitive.venue_presence where expires_at > now()")[0][0]
    result = {
        "fingerprint_matches_baseline": fp[0] == EXPECTED_FINGERPRINT,
        "fingerprint": fp[0],
        "active_venues": int(fp[1]),
        "active_venues_matches_baseline": int(fp[1]) == EXPECTED_ACTIVE_VENUES,
        "synthetic_identities_remaining": int(synthetic),
        "venue_presence_rows": int(presence[0]),
        "venue_presence_distinct_venues": int(presence[1]),
        "presence_event_hash_rows": int(presence_events),
        "besttime_reserved_open_rows": int(open_usage),
        "venue_presence_active_rows": int(active),
        "venues_with_5_or_more_active_contributors": int(k5),
    }
    if a.out:
        Path(a.out).write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps(result))
    return 0


def cmd_delta(a: argparse.Namespace) -> int:
    before = json.loads(Path(a.before).read_text(encoding="utf-8"))
    after = json.loads(Path(a.after).read_text(encoding="utf-8"))
    delta = {k: after.get(k, 0) - before.get(k, 0) for k in sorted(set(before) | set(after))}
    delta = {k: v for k, v in delta.items() if v}
    Path(a.out).write_text(json.dumps(delta, indent=1), encoding="utf-8")
    print(json.dumps({"changed_keys": len(delta), "out": a.out}))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("accounts")
    p.add_argument("--base-url", default="http://127.0.0.1:8765")
    p.add_argument("--plan", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--spread-sources", action="store_true", help="one X-Forwarded-For address per user (E-06)")
    p.set_defaults(fn=cmd_accounts)
    s = sub.add_parser("snapshot")
    s.add_argument("--db", default="rova_s45")
    s.add_argument("--provider-url", default="http://127.0.0.1:8766")
    s.add_argument("--out", required=True)
    s.set_defaults(fn=cmd_snapshot)
    d = sub.add_parser("delta")
    d.add_argument("--before", required=True)
    d.add_argument("--after", required=True)
    d.add_argument("--out", required=True)
    d.set_defaults(fn=cmd_delta)
    i = sub.add_parser("integrity")
    i.add_argument("--db", default="rova_s45")
    i.add_argument("--out")
    i.set_defaults(fn=cmd_integrity)
    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
