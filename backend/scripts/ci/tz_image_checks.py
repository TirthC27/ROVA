"""zoneinfo checks run INSIDE the production image (B-34). Mounted at /ci; the image does not contain scripts/.

    docker run --rm -e PYTHONPATH=/app -v backend/scripts/ci:/ci:ro -v tz.zip:/data/tz.zip:ro -v out:/out \
        rova-api:ci python /ci/tz_image_checks.py --zip /data/tz.zip --out /out/zoneinfo.json

Checks: tz database present and its version, every tzid of the timezone-boundary-builder release loads with
zoneinfo, UTC offsets at fixed instants and across the 2026 transitions against tz_expectations (hard-coded from
the IANA rules), and the open_now daylight-saving assertions of tests/test_venue_corrections.py re-implemented
against the image's own app code (dev dependencies such as pytest are not in the image).
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import platform
import sys
import zoneinfo
from datetime import UTC, datetime, timedelta
from pathlib import Path

import tz_expectations as E


def tz_versions() -> dict:
    out: dict = {"tzpath": list(zoneinfo.TZPATH), "system_tzdata_zi": {}, "pypi_tzdata": None, "dpkg_tzdata": None}
    for p in zoneinfo.TZPATH:
        zi = Path(p) / "tzdata.zi"
        if zi.is_file():
            with zi.open() as fh:
                first = fh.readline().strip()
            out["system_tzdata_zi"][str(zi)] = first.removeprefix("# version ").strip()
    if importlib.util.find_spec("tzdata") is not None:
        import tzdata  # type: ignore[import-not-found]

        out["pypi_tzdata"] = {"package": getattr(tzdata, "__version__", None), "iana": tzdata.IANA_VERSION}
    status = Path("/var/lib/dpkg/status")
    if status.is_file():
        block = None
        for line in status.read_text().splitlines():
            if line.startswith("Package: "):
                block = line.split(": ", 1)[1]
            elif block == "tzdata" and line.startswith("Version: "):
                out["dpkg_tzdata"] = line.split(": ", 1)[1]
    return out


def zone_source(key: str) -> str:
    """Where zoneinfo finds `key` first: a TZPATH directory or the tzdata package (zoneinfo's search order)."""
    for p in zoneinfo.TZPATH:
        if (Path(p) / key).is_file():
            return p
    return "tzdata-package" if importlib.util.find_spec("tzdata") else "missing"


def dataset_tzids(zip_path: Path) -> list[str]:
    from app.domains.discovery.venues.timezones import features

    return sorted({f["properties"]["tzid"] for f in features(zip_path)})


def offset(tz: str, when: datetime) -> str | None:
    return E.fmt_offset(when.astimezone(zoneinfo.ZoneInfo(tz)).utcoffset())


def dst_unit_test() -> list[dict]:
    """tests/test_venue_corrections.py::test_open_now_follows_daylight_saving_time plus 2026 Canada/AU cases,
    run against app.domains.discovery.service.opening_hours() in the image."""
    from app.domains.discovery import service
    from app.domains.discovery.models import Destination

    verified = datetime(2026, 1, 1, tzinfo=UTC)
    cases = [
        # (tz, hours, UTC instant, expected open_now, note)
        ("America/New_York", [{"day": 3, "open": "09:00", "close": "17:00"}], (2026, 1, 15, 14, 30), True, "09:30 EST"),
        (
            "America/New_York",
            [{"day": 3, "open": "09:00", "close": "17:00"}],
            (2026, 1, 15, 13, 30),
            False,
            "08:30 EST",
        ),
        ("America/New_York", [{"day": 3, "open": "09:00", "close": "17:00"}], (2026, 7, 16, 13, 30), True, "09:30 EDT"),
        (
            "America/New_York",
            [{"day": 3, "open": "09:00", "close": "17:00"}],
            (2026, 7, 16, 21, 30),
            False,
            "17:30 EDT",
        ),
        # Thursday 2026-12-17: Vancouver -07 (tzdb 2026b); a stale database says 08:30 PST -> closed.
        (
            "America/Vancouver",
            [{"day": 3, "open": "09:00", "close": "17:00"}],
            (2026, 12, 17, 16, 30),
            True,
            "09:30 MST",
        ),
        # Thursday 2026-12-17: Edmonton -06 (tzdb 2026c); a stale database says 16:30 MST -> open.
        (
            "America/Edmonton",
            [{"day": 3, "open": "09:00", "close": "17:00"}],
            (2026, 12, 17, 23, 30),
            False,
            "17:30 CST",
        ),
        # Saturday 2026-01-17 23:30 UTC = Sunday 10:30 AEDT (+11): Sunday hours.
        (
            "Australia/Sydney",
            [{"day": 6, "open": "10:00", "close": "11:00"}],
            (2026, 1, 17, 23, 30),
            True,
            "10:30 AEDT",
        ),
        # Saturday 2026-07-18 23:30 UTC = Sunday 09:30 AEST (+10): before opening.
        (
            "Australia/Sydney",
            [{"day": 6, "open": "10:00", "close": "11:00"}],
            (2026, 7, 18, 23, 30),
            False,
            "09:30 AEST",
        ),
        # Crossing midnight, Lord Howe +10:30 in July: Fri 2026-07-17 13:45 UTC = Sat 00:15 local; Friday 22:00-01:00.
        ("Australia/Lord_Howe", [{"day": 4, "open": "22:00", "close": "01:00"}], (2026, 7, 17, 13, 45), True, "00:15"),
    ]
    out = []
    for tz, hours, ts, expected, note in cases:
        d = Destination(timezone=tz, opening_hours=hours, hours_verified_at=verified)
        got = service.opening_hours(d, "x", datetime(*ts, tzinfo=UTC)).open_now
        out.append(
            {
                "timezone": tz,
                "utc": datetime(*ts, tzinfo=UTC).isoformat(),
                "note": note,
                "expected": expected,
                "observed": got,
                "ok": got is expected,
            }
        )
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()

    failures: list[str] = []
    versions = tz_versions()
    available = zoneinfo.available_timezones()
    res: dict = {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "tz_versions": versions,
        "available_timezones": len(available),
    }
    if len(available) < 400:
        failures.append(f"only {len(available)} zones available: no usable tz database")
    # zoneinfo reads the first TZPATH directory that has the zone, then falls back to the tzdata package.
    zi = list(versions["system_tzdata_zi"].values())
    dpkg = (versions["dpkg_tzdata"] or "").split("-")[0] or None
    effective = zi[0] if zi else dpkg or (versions["pypi_tzdata"] or {}).get("iana")
    res["effective_tzdb_version"] = effective
    if not effective or effective < E.MIN_TZDB_VERSION:
        failures.append(f"tz database {effective} is older than {E.MIN_TZDB_VERSION} (2026 Canada/Cuba rules)")

    ids = dataset_tzids(a.zip)
    bad, sources = {}, {}
    for key in ids:
        try:
            zoneinfo.ZoneInfo(key).utcoffset(datetime(2026, 6, 1))
        except Exception as e:  # noqa: BLE001
            bad[key] = repr(e)
        src = zone_source(key)
        sources[src] = sources.get(src, 0) + 1
    res["dataset"] = {
        "release": E.TZ_RELEASE,
        "tzids": len(ids),
        "load_errors": bad,
        "found_in": sources,
        "not_in_available_timezones": sorted(set(ids) - available),
    }
    if bad:
        failures.append(f"{len(bad)} dataset tzids do not load: {sorted(bad)[:10]}")

    seasonal = []
    for tz, *exp in E.SEASONAL:
        for inst, e in zip((E.JAN, E.JUL, E.DEC), exp, strict=True):
            got = offset(tz, E.parse_utc(inst))
            seasonal.append({"timezone": tz, "utc": inst, "expected": e, "observed": got, "ok": got == e})
    transitions = []
    for tz, inst, before, after, note in E.TRANSITIONS:
        t = E.parse_utc(inst)
        gb, ga = offset(tz, t - timedelta(seconds=1)), offset(tz, t)
        transitions.append(
            {
                "timezone": tz,
                "utc": inst,
                "note": note,
                "expected_before": before,
                "observed_before": gb,
                "expected_at": after,
                "observed_at": ga,
                "ok": (gb, ga) == (before, after),
            }
        )
    res["seasonal"] = seasonal
    res["transitions"] = transitions
    failures += [
        f"offset {c['timezone']} {c['utc']}: {c['observed']} != {c['expected']}" for c in seasonal if not c["ok"]
    ]
    failures += [f"transition {c['timezone']} {c['utc']}" for c in transitions if not c["ok"]]

    res["open_now_dst_unit_test"] = dst_unit_test()
    failures += [f"open_now {c['timezone']} {c['utc']}" for c in res["open_now_dst_unit_test"] if not c["ok"]]

    res["checks"] = {
        "seasonal": len(seasonal),
        "transitions": len(transitions),
        "open_now_cases": len(res["open_now_dst_unit_test"]),
    }
    res["failures"] = failures
    res["ok"] = not failures
    a.out.write_text(json.dumps(res, indent=2))
    print(json.dumps({k: v for k, v in res.items() if k not in ("seasonal", "transitions")}, indent=2))
    for f in failures:
        print("FAIL:", f)
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
