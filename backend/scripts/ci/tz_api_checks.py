"""API steps of the Docker timezone validation (B-34). Runs on the CI runner (outside the image), stdlib only.

    python3 tz_api_checks.py spec --out hours_spec.json      # opening hours + expected open_now, from the clock
    python3 tz_api_checks.py check --base-url http://127.0.0.1:8000 --spec hours_spec.json --out api.json

Expected open_now is computed here from the hard-coded IANA offsets in tz_expectations (not with zoneinfo and not
with the image), using a re-implementation of the service rule. Windows are 60 minutes wide and placed so that the
answer is unambiguous for at least 20 minutes after the spec is generated.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path

import tz_expectations as E

VENUES = {k: (name, lat, lon, tz) for k, name, lat, lon, _cc, tz in E.VENUES}


def window(local: datetime) -> list[dict]:
    end = local + timedelta(minutes=60)
    return [{"day": local.weekday(), "open": local.strftime("%H:%M"), "close": end.strftime("%H:%M")}]


def spec(now: datetime) -> dict:
    out: dict = {"generated_at": now.isoformat(), "venues": {}}
    for key, kind in E.HOURS.items():
        _name, _lat, _lon, tz = VENUES[key]
        # Hours are local wall-clock times. For a venue without a known timezone any local time will do.
        off = E.offset_at(tz, now) if tz else timedelta(0)
        local = (now + off).replace(tzinfo=None, second=0, microsecond=0)
        start = local - timedelta(minutes=20) if kind == "open" else local + timedelta(hours=3)
        hours = window(start)
        expected = E.window_open_now(hours, local) if tz else None
        item = {
            "timezone": tz,
            "kind": kind,
            "expected_offset": E.fmt_offset(off) if tz else None,
            "expected_local_time": local.isoformat() if tz else None,
            "hours": hours,
            "expected_open_now": expected,
        }
        if tz in E.STALE_TIMELINES:
            stale_local = (now + E.offset_at(tz, now, E.STALE_TIMELINES)).replace(tzinfo=None, second=0, microsecond=0)
            item["open_now_with_pre_2026b_tzdb"] = E.window_open_now(hours, stale_local)
        if kind == "open" and tz and expected is not True or kind == "closed" and expected is not False:
            raise SystemExit(f"internal error: {key} window does not give {kind}")
        out["venues"][key] = item
    return out


def get(base: str, path: str, **params: object) -> tuple[int, dict, dict]:
    url = f"{base}{path}" + (f"?{urllib.parse.urlencode(params)}" if params else "")
    req = urllib.request.Request(url, headers={"Accept": "application/json"})  # noqa: S310 (http://127.0.0.1 only)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:  # noqa: S310
            return r.status, {"x-rova-mode": r.headers.get("X-ROVA-Mode")}, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, {"x-rova-mode": e.headers.get("X-ROVA-Mode")}, json.loads(e.read() or b"{}")


def check(base: str, sp: dict) -> dict:
    failures: list[str] = []
    gen = datetime.fromisoformat(sp["generated_at"])
    if datetime.now(UTC) - gen > timedelta(minutes=20):
        failures.append("hours spec is older than 20 minutes; expectations may no longer hold")

    # 1. List near New York (radius 2 km): the TEST venue is found and no other TEST venue is.
    st, hdr, body = get(base, "/api/v1/destinations", lat=40.7580, lon=-73.9855, radius_m=2000)
    names = [i["name"] for i in body.get("items", [])] if st == 200 else []
    nearby = {"status": st, "mode_header": hdr.get("x-rova-mode"), "names": names}
    if st != 200 or names != ["TEST New York Times Square"] or nearby["mode_header"] != "live":
        failures.append(f"list near New York: {st} {names}")

    # 2. Details for each venue with hours: find the id through the list endpoint, then compare opening_hours.
    details = {}
    for key, item in sp["venues"].items():
        name, lat, lon, tz = VENUES[key]
        st, _h, page = get(base, "/api/v1/destinations", lat=lat, lon=lon, radius_m=1000)
        ids = [i["id"] for i in page.get("items", []) if i["name"] == name] if st == 200 else []
        if len(ids) != 1:
            failures.append(f"{key}: list lookup {st} found {len(ids)}")
            continue
        st, _h, d = get(base, f"/api/v1/destinations/{ids[0]}")
        oh = d.get("opening_hours") or {}
        row = {
            "id": ids[0],
            "status": st,
            "hours_status": oh.get("status"),
            "expected_timezone": tz,
            "observed_timezone": oh.get("timezone"),
            "expected_open_now": item["expected_open_now"],
            "observed_open_now": oh.get("open_now"),
            "weekly": oh.get("weekly"),
            "expected_local_time": item["expected_local_time"],
        }
        if "open_now_with_pre_2026b_tzdb" in item:
            row["open_now_with_pre_2026b_tzdb"] = item["open_now_with_pre_2026b_tzdb"]
        row["ok"] = (
            st == 200
            and oh.get("status") == "verified"
            and oh.get("timezone") == tz
            and oh.get("open_now") is item["expected_open_now"]
        )
        if not row["ok"]:
            failures.append(f"{key}: {row}")
        details[key] = row
    return {
        "checked_at": datetime.now(UTC).isoformat(),
        "nearby_new_york": nearby,
        "details": details,
        "failures": failures,
        "ok": not failures,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("spec")
    p.add_argument("--out", type=Path, required=True)
    p = sub.add_parser("check")
    p.add_argument("--base-url", default="http://127.0.0.1:8000")
    p.add_argument("--spec", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    if a.cmd == "spec":
        res = spec(datetime.now(UTC))
    else:
        t0 = time.monotonic()
        res = check(a.base_url, json.loads(a.spec.read_text()))
        res["seconds"] = round(time.monotonic() - t0, 2)
    a.out.write_text(json.dumps(res, indent=2))
    print(json.dumps(res, indent=2))
    for f in res.get("failures", []):
        print("FAIL:", f)
    return 0 if res.get("ok", True) else 1


if __name__ == "__main__":
    sys.exit(main())
