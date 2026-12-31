"""Hard-coded expectations for the Docker timezone validation (B-34). Standard library only.

Everything here is written down from the IANA tz database rules (tzdb 2026f, https://data.iana.org/time-zones/)
and from the timezone-boundary-builder 2026f land polygons, NOT computed with zoneinfo, so the checks in the
image compare zoneinfo against an independent source. Offsets are UTC offsets ("+05:30", "-03:30").

Rules used (tzdb 2026f):
* US: DST from the 2nd Sunday of March 02:00 local to the 1st Sunday of November 02:00 local
  (2026-03-08 / 2026-11-01; 2027-03-14 / 2027-11-07). Arizona (America/Phoenix) and Hawaii have no DST.
* Canada: same dates; Newfoundland (America/St_Johns) -03:30 / -02:30; Saskatchewan (America/Regina) -06 all year;
  Yukon (America/Whitehorse) -07 all year since 2020.
  tzdb 2026b: British Columbia (America/Vancouver) stays on -07 after the 2026-03-08 spring forward.
  tzdb 2026c: Alberta (America/Edmonton) stays on -06 after 2026-03-08.
  tzdb 2026d: Northwest Territories (America/Inuvik) stays on -06 after 2026-11-01.
  tzdb 2026e: Manitoba (America/Winnipeg) stays on -05 after 2026-03-08.
  (tzdb models the legal change as a switch from DST to standard time at 2026-11-01 02:00 with no offset change.)
* Cuba (America/Havana), tzdb 2026f: no fall back on 2026-11-01; -04 through 2027-11-07.
* Morocco (Africa/Casablanca), tzdb 2026c: permanent +00 from 2026-09-20 (before: +01, +00 during Ramadan).
* EU and UK: DST from the last Sunday of March 01:00 UTC to the last Sunday of October 01:00 UTC
  (2026-03-29 / 2026-10-25). Canary Islands follow the UK offsets (+00/+01).
* Australia (NSW, Victoria, ACT, Tasmania, South Australia, Broken Hill): DST from the 1st Sunday of October 02:00
  standard time to the 1st Sunday of April 03:00 daylight time (2026-04-05 / 2026-10-04; 2027-04-04 / 2027-10-03).
  Lord Howe Island: +10:30 / +11 (30-minute DST), both changes at 02:00 local.
  Queensland, Northern Territory, Western Australia (incl. Eucla +08:45): no DST.
* No DST: India +05:30, Nepal +05:45, Singapore +08, UAE +04, Philippines +08, Reunion +04, Martinique -04.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

TZ_RELEASE = "2026f"
TZDB_VERSION = "2026f"  # tz database version the expectations below are written against
# Minimum tz database version that has every 2026 rule change listed above (Cuba arrived last, in 2026f).
MIN_TZDB_VERSION = "2026f"

JAN = "2026-01-15T12:00:00Z"
JUL = "2026-07-15T12:00:00Z"
DEC = "2026-12-15T12:00:00Z"  # after the 2026 Canadian/Cuban/Moroccan changes

# (tzid, January, July, December 2026) offsets at the instants above.
SEASONAL: list[tuple[str, str, str, str]] = [
    ("America/New_York", "-05:00", "-04:00", "-05:00"),
    ("America/Chicago", "-06:00", "-05:00", "-06:00"),
    ("America/Denver", "-07:00", "-06:00", "-07:00"),
    ("America/Phoenix", "-07:00", "-07:00", "-07:00"),
    ("America/Los_Angeles", "-08:00", "-07:00", "-08:00"),
    ("America/Anchorage", "-09:00", "-08:00", "-09:00"),
    ("Pacific/Honolulu", "-10:00", "-10:00", "-10:00"),
    ("America/St_Johns", "-03:30", "-02:30", "-03:30"),
    ("America/Halifax", "-04:00", "-03:00", "-04:00"),
    ("America/Toronto", "-05:00", "-04:00", "-05:00"),
    ("America/Winnipeg", "-06:00", "-05:00", "-05:00"),  # tzdb 2026e
    ("America/Regina", "-06:00", "-06:00", "-06:00"),
    ("America/Edmonton", "-07:00", "-06:00", "-06:00"),  # tzdb 2026c
    ("America/Inuvik", "-07:00", "-06:00", "-06:00"),  # tzdb 2026d
    ("America/Vancouver", "-08:00", "-07:00", "-07:00"),  # tzdb 2026b
    ("America/Whitehorse", "-07:00", "-07:00", "-07:00"),
    ("America/Havana", "-05:00", "-04:00", "-04:00"),  # tzdb 2026f
    ("Africa/Casablanca", "+01:00", "+01:00", "+00:00"),  # tzdb 2026c
    ("Australia/Sydney", "+11:00", "+10:00", "+11:00"),
    ("Australia/Brisbane", "+10:00", "+10:00", "+10:00"),
    ("Australia/Adelaide", "+10:30", "+09:30", "+10:30"),
    ("Australia/Broken_Hill", "+10:30", "+09:30", "+10:30"),
    ("Australia/Darwin", "+09:30", "+09:30", "+09:30"),
    ("Australia/Perth", "+08:00", "+08:00", "+08:00"),
    ("Australia/Eucla", "+08:45", "+08:45", "+08:45"),
    ("Australia/Lord_Howe", "+11:00", "+10:30", "+11:00"),
    ("Europe/Berlin", "+01:00", "+02:00", "+01:00"),
    ("Europe/London", "+00:00", "+01:00", "+00:00"),
    ("Europe/Paris", "+01:00", "+02:00", "+01:00"),
    ("Europe/Madrid", "+01:00", "+02:00", "+01:00"),
    ("Atlantic/Canary", "+00:00", "+01:00", "+00:00"),
    ("Indian/Reunion", "+04:00", "+04:00", "+04:00"),
    ("America/Martinique", "-04:00", "-04:00", "-04:00"),
    ("Asia/Kolkata", "+05:30", "+05:30", "+05:30"),
    ("Asia/Kathmandu", "+05:45", "+05:45", "+05:45"),
    ("Asia/Singapore", "+08:00", "+08:00", "+08:00"),
    ("Asia/Dubai", "+04:00", "+04:00", "+04:00"),
    ("Asia/Manila", "+08:00", "+08:00", "+08:00"),
    ("Indian/Kerguelen", "+05:00", "+05:00", "+05:00"),
    ("Etc/GMT-5", "+05:00", "+05:00", "+05:00"),
    ("Etc/GMT-8", "+08:00", "+08:00", "+08:00"),
]

# (tzid, transition instant UTC, offset 1 s before, offset at the instant, note)
TRANSITIONS: list[tuple[str, str, str, str, str]] = [
    ("America/New_York", "2026-03-08T07:00:00Z", "-05:00", "-04:00", "US spring forward 02:00 EST"),
    ("America/New_York", "2026-11-01T06:00:00Z", "-04:00", "-05:00", "US fall back 02:00 EDT"),
    ("America/Los_Angeles", "2026-03-08T10:00:00Z", "-08:00", "-07:00", "US spring forward 02:00 PST"),
    ("America/Los_Angeles", "2026-11-01T09:00:00Z", "-07:00", "-08:00", "US fall back 02:00 PDT"),
    ("America/Phoenix", "2026-03-08T09:00:00Z", "-07:00", "-07:00", "Arizona: no DST (Denver changes here)"),
    ("America/St_Johns", "2026-03-08T05:30:00Z", "-03:30", "-02:30", "Newfoundland spring forward 02:00 NST"),
    ("America/St_Johns", "2026-11-01T04:30:00Z", "-02:30", "-03:30", "Newfoundland fall back 02:00 NDT"),
    ("America/Vancouver", "2026-03-08T10:00:00Z", "-08:00", "-07:00", "BC last spring forward"),
    ("America/Vancouver", "2026-11-01T09:00:00Z", "-07:00", "-07:00", "BC no fall back (tzdb 2026b)"),
    ("America/Edmonton", "2026-11-01T08:00:00Z", "-06:00", "-06:00", "Alberta no fall back (tzdb 2026c)"),
    ("America/Winnipeg", "2026-11-01T07:00:00Z", "-05:00", "-05:00", "Manitoba no fall back (tzdb 2026e)"),
    ("Europe/Berlin", "2026-03-29T01:00:00Z", "+01:00", "+02:00", "EU spring forward 01:00 UTC"),
    ("Europe/Berlin", "2026-10-25T01:00:00Z", "+02:00", "+01:00", "EU fall back 01:00 UTC"),
    ("Europe/London", "2026-03-29T01:00:00Z", "+00:00", "+01:00", "UK spring forward 01:00 UTC"),
    ("Europe/London", "2026-10-25T01:00:00Z", "+01:00", "+00:00", "UK fall back 01:00 UTC"),
    ("Australia/Sydney", "2026-04-04T16:00:00Z", "+11:00", "+10:00", "AU DST ends 03:00 AEDT 2026-04-05"),
    ("Australia/Sydney", "2026-10-03T16:00:00Z", "+10:00", "+11:00", "AU DST starts 02:00 AEST 2026-10-04"),
    ("Australia/Adelaide", "2026-04-04T16:30:00Z", "+10:30", "+09:30", "SA DST ends 03:00 ACDT"),
    ("Australia/Adelaide", "2026-10-03T16:30:00Z", "+09:30", "+10:30", "SA DST starts 02:00 ACST"),
    ("Australia/Brisbane", "2026-04-04T16:00:00Z", "+10:00", "+10:00", "Queensland: no DST"),
    ("Australia/Lord_Howe", "2026-04-04T15:00:00Z", "+11:00", "+10:30", "Lord Howe DST ends 02:00 +11"),
    ("Australia/Lord_Howe", "2026-10-03T15:30:00Z", "+10:30", "+11:00", "Lord Howe DST starts 02:00 +10:30"),
]

# Offset timelines (start offset, then [(UTC instant, new offset)]) for the zones used by the API open_now check.
# Valid from 2026-01-01 until VALID_UNTIL; the API check refuses to run outside that window.
VALID_UNTIL = datetime(2028, 1, 1, tzinfo=UTC)
TIMELINES: dict[str, tuple[str, list[tuple[str, str]]]] = {
    "America/New_York": (
        "-05:00",
        [
            ("2026-03-08T07:00:00Z", "-04:00"),
            ("2026-11-01T06:00:00Z", "-05:00"),
            ("2027-03-14T07:00:00Z", "-04:00"),
            ("2027-11-07T06:00:00Z", "-05:00"),
        ],
    ),
    "America/Vancouver": ("-08:00", [("2026-03-08T10:00:00Z", "-07:00")]),  # permanent -07 (tzdb 2026b)
    "Australia/Sydney": (
        "+11:00",
        [
            ("2026-04-04T16:00:00Z", "+10:00"),
            ("2026-10-03T16:00:00Z", "+11:00"),
            ("2027-04-03T16:00:00Z", "+10:00"),
            ("2027-10-02T16:00:00Z", "+11:00"),
        ],
    ),
    "Asia/Kolkata": ("+05:30", []),
}
# What a tz database older than 2026b would say for Vancouver now (used only to explain a failure).
STALE_TIMELINES: dict[str, tuple[str, list[tuple[str, str]]]] = {
    "America/Vancouver": (
        "-08:00",
        [
            ("2026-03-08T10:00:00Z", "-07:00"),
            ("2026-11-01T09:00:00Z", "-08:00"),
            ("2027-03-14T10:00:00Z", "-07:00"),
            ("2027-11-07T09:00:00Z", "-08:00"),
        ],
    ),
}

DATA_SOURCE_KEY = "test-ci-timezones"

# TEST venues: key, name, lat, lon, ISO country code, expected IANA id (None = no land polygon within 25 km).
# Expected ids were determined from the timezone-boundary-builder 2026f land polygons (point in polygon).
VENUES: list[tuple[str, str, float, float, str, str | None]] = [
    ("us-new-york", "TEST New York Times Square", 40.7580, -73.9855, "US", "America/New_York"),
    ("us-chicago", "TEST Chicago Loop", 41.8781, -87.6298, "US", "America/Chicago"),
    ("us-denver", "TEST Denver Civic Center", 39.7392, -104.9903, "US", "America/Denver"),
    ("us-phoenix", "TEST Phoenix Downtown", 33.4484, -112.0740, "US", "America/Phoenix"),
    ("us-los-angeles", "TEST Los Angeles City Hall", 34.0522, -118.2437, "US", "America/Los_Angeles"),
    ("us-anchorage", "TEST Anchorage Downtown", 61.2181, -149.9003, "US", "America/Anchorage"),
    ("us-honolulu", "TEST Honolulu Downtown", 21.3069, -157.8583, "US", "Pacific/Honolulu"),
    ("ca-st-johns", "TEST St. John's Downtown", 47.5615, -52.7126, "CA", "America/St_Johns"),
    ("ca-halifax", "TEST Halifax Downtown", 44.6488, -63.5752, "CA", "America/Halifax"),
    ("ca-toronto", "TEST Toronto City Hall", 43.6532, -79.3832, "CA", "America/Toronto"),
    ("ca-winnipeg", "TEST Winnipeg Downtown", 49.8951, -97.1384, "CA", "America/Winnipeg"),
    ("ca-regina", "TEST Regina Downtown", 50.4452, -104.6189, "CA", "America/Regina"),
    ("ca-edmonton", "TEST Edmonton Downtown", 53.5461, -113.4938, "CA", "America/Edmonton"),
    ("ca-vancouver", "TEST Vancouver Downtown", 49.2827, -123.1207, "CA", "America/Vancouver"),
    ("ca-whitehorse", "TEST Whitehorse Downtown", 60.7212, -135.0568, "CA", "America/Whitehorse"),
    ("au-sydney", "TEST Sydney Opera House", -33.8568, 151.2153, "AU", "Australia/Sydney"),
    ("au-brisbane", "TEST Brisbane CBD", -27.4698, 153.0251, "AU", "Australia/Brisbane"),
    ("au-adelaide", "TEST Adelaide CBD", -34.9285, 138.6007, "AU", "Australia/Adelaide"),
    ("au-darwin", "TEST Darwin CBD", -12.4634, 130.8456, "AU", "Australia/Darwin"),
    ("au-perth", "TEST Perth CBD", -31.9505, 115.8605, "AU", "Australia/Perth"),
    ("au-eucla", "TEST Eucla", -31.6772, 128.8833, "AU", "Australia/Eucla"),
    ("au-lord-howe", "TEST Lord Howe Island", -31.5553, 159.0821, "AU", "Australia/Lord_Howe"),
    ("au-broken-hill", "TEST Broken Hill", -31.9539, 141.4539, "AU", "Australia/Broken_Hill"),
    ("fr-paris", "TEST Paris Eiffel Tower", 48.8584, 2.2945, "FR", "Europe/Paris"),
    ("fr-reunion", "TEST Saint-Denis Reunion", -20.8789, 55.4481, "RE", "Indian/Reunion"),
    ("fr-martinique", "TEST Fort-de-France Martinique", 14.6161, -61.0588, "MQ", "America/Martinique"),
    ("es-madrid", "TEST Madrid Puerta del Sol", 40.4168, -3.7038, "ES", "Europe/Madrid"),
    ("es-canary", "TEST Las Palmas de Gran Canaria", 28.1235, -15.4363, "ES", "Atlantic/Canary"),
    ("in-goa", "TEST Panaji Goa", 15.4909, 73.8278, "IN", "Asia/Kolkata"),
    ("sg-singapore", "TEST Singapore Marina Bay", 1.2868, 103.8545, "SG", "Asia/Singapore"),
    ("ae-dubai", "TEST Dubai Downtown", 25.1972, 55.2744, "AE", "Asia/Dubai"),
    ("ph-manila", "TEST Manila", 14.5995, 120.9842, "PH", "Asia/Manila"),
    # Remote Australian external territories without permanent population. Not covered by the land dataset.
    ("hm-heard", "TEST Heard Island", -53.1, 73.5, "HM", None),
    ("hm-mcdonald", "TEST McDonald Islands", -53.03, 72.6, "HM", None),
    ("au-ashmore", "TEST Ashmore Reef West Islet", -12.24, 122.96, "AU", None),
    ("au-cartier", "TEST Cartier Island", -12.53, 123.55, "AU", None),
]
REMOTE = {"hm-heard", "hm-mcdonald", "au-ashmore", "au-cartier"}
# What the "with-oceans" 2026f dataset would return (nautical zones by 15-degree longitude band), for the report.
WITH_OCEANS = {
    "hm-heard": "Etc/GMT-5",
    "hm-mcdonald": "Etc/GMT-5",
    "au-ashmore": "Etc/GMT-8",
    "au-cartier": "Etc/GMT-8",
}

# Venues that get verified opening hours for the API check: key -> (window kind).
# "open": a 60-minute window around the current local time computed from TIMELINES (open now).
# "closed": a 60-minute window starting 3 h after the current local time (closed now).
HOURS: dict[str, str] = {
    "ca-vancouver": "open",  # with a pre-2026b tz database local time is 1 h earlier -> closed
    "us-new-york": "closed",
    "au-sydney": "open",
    "in-goa": "open",
    "hm-heard": "open",  # timezone unknown -> open_now must be null (never guessed)
}


def parse_utc(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(UTC)


def fmt_offset(td: timedelta | None) -> str | None:
    if td is None:
        return None
    m = int(td.total_seconds() // 60)
    sign = "-" if m < 0 else "+"
    m = abs(m)
    return f"{sign}{m // 60:02d}:{m % 60:02d}"


def parse_offset(s: str) -> timedelta:
    sign = -1 if s[0] == "-" else 1
    h, m = s[1:].split(":")
    return sign * timedelta(hours=int(h), minutes=int(m))


def offset_at(tzid: str, when: datetime, timelines: dict | None = None) -> timedelta:
    """Expected UTC offset from the hard-coded timelines (independent of zoneinfo)."""
    if not datetime(2026, 1, 1, tzinfo=UTC) <= when < VALID_UNTIL:
        raise ValueError(f"{when.isoformat()} is outside the hard-coded timelines; extend TIMELINES")
    start, changes = (timelines or TIMELINES)[tzid]
    off = start
    for at, new in changes:
        if when >= parse_utc(at):
            off = new
    return parse_offset(off)


def window_open_now(hours: list[dict], local: datetime) -> bool:
    """The rule of app.domains.discovery.service.opening_hours(), re-implemented with the stdlib."""
    hm = local.strftime("%H:%M")
    wd = local.weekday()
    for h in hours:
        if h["close"] > h["open"]:
            if h["day"] == wd and h["open"] <= hm < h["close"]:
                return True
        elif (h["day"] == wd and hm >= h["open"]) or (h["day"] == (wd - 1) % 7 and hm < h["close"]):
            return True
    return False
