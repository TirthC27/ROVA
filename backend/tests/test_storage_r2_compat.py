"""Cloudflare R2 compatibility of the S3 presigner in app/core/storage.py. No database, no network, no credentials.

Run standalone (tests/conftest.py has autouse fixtures that need PostgreSQL, so skip it):

    uv run python -m pytest -p no:cacheprovider tests/test_storage_r2_compat.py --noconftest

The reference signer below is written from the AWS Signature Version 4 query-auth specification
("Authenticating Requests: Using Query Parameters"), independently of storage.py: its own RFC 3986 encoder,
its own canonical request builder and a server-style verifier that re-derives the signature from the URL alone.
It is first checked against the AWS documented presigned GET example, then used to check storage.py output for
R2 endpoints. R2 facts used here (fetched 2026-12-25, docs/backend/R2_STORAGE_EVALUATION.md):

* S3 endpoint `https://<ACCOUNT_ID>.r2.cloudflarestorage.com`; jurisdiction endpoints `<ACCOUNT_ID>.eu.…`.
* Region `auto`; `us-east-1` and an empty value alias to `auto`.
* Presigned URL expiry from 1 second to 7 days (604,800 s).
* AWS CLI presign output is path-style: `https://<ACCOUNT_ID>.r2.cloudflarestorage.com/<bucket>/<key>?X-Amz-...`.

All identifiers and keys are fake.
"""

from __future__ import annotations

import hashlib
import hmac
import urllib.parse
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import SecretStr, ValidationError

from app.core import config, storage
from app.core.errors import ApiError

ACCOUNT_ID = "0123456789abcdef0123456789abcdef"  # 32 hex characters, like a Cloudflare account ID
R2_ENDPOINT = f"https://{ACCOUNT_ID}.r2.cloudflarestorage.com"
BUCKET = "rova-maps"
KEY = "maps/goa/v1/basemap.pmtiles"
ACCESS_KEY = "R2EXAMPLEACCESSKEYID0000000000000"
SECRET_KEY = "r2examplesecretaccesskey0000000000000000000000000000000000000000"  # SHA-256-hex-like length
NOW = datetime(2026, 12, 25, 6, 30, 0, tzinfo=UTC)
R2_MAX_EXPIRES = 604_800  # 7 days, R2 presigned URL limit
# Regression pin for the R2 example below, computed with the reference signer (not with storage.py).
R2_GOLDEN_SIGNATURE = "e4c94e1f5904bb4b52f99d2ce8f0cede2e6f73109486278f7fa9edc018bc193e"
QUERY_KEYS = {
    "X-Amz-Algorithm",
    "X-Amz-Credential",
    "X-Amz-Date",
    "X-Amz-Expires",
    "X-Amz-SignedHeaders",
    "X-Amz-Signature",
}

# --- Independent SigV4 reference ---------------------------------------------------------------------------

_UNRESERVED = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_.~")


def uri_encode(value: str, *, keep_slash: bool) -> str:
    """UriEncode() from the SigV4 spec: every byte except unreserved characters as %XX (upper-case hex)."""
    out = []
    for byte in value.encode("utf-8"):
        ch = chr(byte)
        if ch in _UNRESERVED or (keep_slash and ch == "/"):
            out.append(ch)
        else:
            out.append(f"%{byte:02X}")
    return "".join(out)


def _hmac(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()


def signing_key(secret: str, date: str, region: str, service: str = "s3") -> bytes:
    return _hmac(_hmac(_hmac(_hmac(("AWS4" + secret).encode("utf-8"), date), region), service), "aws4_request")


def canonical_query(query: dict[str, str]) -> str:
    """Encode names and values, then sort by encoded name (SigV4 CanonicalQueryString)."""
    encoded = sorted((uri_encode(k, keep_slash=False), uri_encode(v, keep_slash=False)) for k, v in query.items())
    return "&".join(f"{k}={v}" for k, v in encoded)


def canonical_request(method: str, path: str, query: dict[str, str], host: str) -> str:
    cqs = canonical_query(query)
    return "\n".join(
        [method, uri_encode(path, keep_slash=True), cqs, f"host:{host.strip()}", "", "host", "UNSIGNED-PAYLOAD"]
    )


def reference_presign(
    *, host: str, path: str, access: str, secret: str, region: str, when: datetime, expires: int, scheme="https"
) -> str:
    amz_date = when.strftime("%Y%m%dT%H%M%SZ")
    scope = f"{when:%Y%m%d}/{region}/s3/aws4_request"
    query = {
        "X-Amz-Algorithm": "AWS4-HMAC-SHA256",
        "X-Amz-Credential": f"{access}/{scope}",
        "X-Amz-Date": amz_date,
        "X-Amz-Expires": str(expires),
        "X-Amz-SignedHeaders": "host",
    }
    creq = canonical_request("GET", path, query, host)
    sts = "\n".join(["AWS4-HMAC-SHA256", amz_date, scope, hashlib.sha256(creq.encode("utf-8")).hexdigest()])
    sig = hmac.new(signing_key(secret, f"{when:%Y%m%d}", region), sts.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{scheme}://{host}{uri_encode(path, keep_slash=True)}?{canonical_query(query)}&X-Amz-Signature={sig}"


def server_verify(url: str, secret: str) -> dict[str, str]:
    """What an S3-compatible server does with a query-signed GET: rebuild the canonical request from the URL
    as received and compare signatures. Returns the decoded query parameters."""
    u = urllib.parse.urlsplit(url)
    pairs = urllib.parse.parse_qsl(u.query, keep_blank_values=True, strict_parsing=True)
    params = dict(pairs)
    assert len(params) == len(pairs), "duplicate query parameters"
    signature = params.pop("X-Amz-Signature")
    access, date, region, service, terminator = params["X-Amz-Credential"].split("/")
    assert (service, terminator) == ("s3", "aws4_request")
    assert params["X-Amz-Date"].startswith(date)
    creq = canonical_request("GET", urllib.parse.unquote(u.path), params, u.netloc)
    scope = f"{date}/{region}/s3/aws4_request"
    sts = "\n".join(["AWS4-HMAC-SHA256", params["X-Amz-Date"], scope, hashlib.sha256(creq.encode()).hexdigest()])
    expected = hmac.new(signing_key(secret, date, region), sts.encode(), hashlib.sha256).hexdigest()
    assert hmac.compare_digest(signature, expected), "signature does not verify"
    return {**params, "X-Amz-Signature": signature, "_access": access, "_region": region}


def _r2(**overrides: object) -> str:
    args: dict[str, object] = dict(
        now=NOW,
        access_key=ACCESS_KEY,
        secret_key=SECRET_KEY,
        region="auto",
        endpoint=R2_ENDPOINT,
        bucket=BUCKET,
    )
    args.update(overrides)
    key = str(args.pop("key", KEY))
    ttl = int(args.pop("ttl", 3600))  # type: ignore[call-overload]
    return storage.s3_presign(key, ttl, **args)  # type: ignore[arg-type]


# --- Tests -------------------------------------------------------------------------------------------------


def test_reference_signer_matches_aws_documented_vector():
    """AWS SigV4 query-auth example: GET examplebucket/test.txt, 2013-05-24T00:00:00Z, 86400 s, us-east-1."""
    url = reference_presign(
        host="examplebucket.s3.amazonaws.com",
        path="/test.txt",
        access="AKIAIOSFODNN7EXAMPLE",
        secret="wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY",
        region="us-east-1",
        when=datetime(2013, 5, 24, tzinfo=UTC),
        expires=86400,
    )
    assert url.endswith("X-Amz-Signature=aeeed9bbccd4d02ee5c0109b86d86835f995330da4c265957d157751f604d404")
    server_verify(url, "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY")


def test_r2_path_style_presign_matches_reference_byte_for_byte():
    expected = reference_presign(
        host=f"{ACCOUNT_ID}.r2.cloudflarestorage.com",
        path=f"/{BUCKET}/{KEY}",
        access=ACCESS_KEY,
        secret=SECRET_KEY,
        region="auto",
        when=NOW,
        expires=3600,
    )
    assert _r2() == expected
    assert expected.endswith("X-Amz-Signature=" + R2_GOLDEN_SIGNATURE)


def test_r2_url_layout_matches_documented_format():
    url = _r2()
    u = urllib.parse.urlsplit(url)
    assert u.scheme == "https"
    assert u.netloc == f"{ACCOUNT_ID}.r2.cloudflarestorage.com"
    # Path-style, as in the R2 docs' AWS CLI presign output: /<bucket>/<key>
    assert u.path == f"/{BUCKET}/{KEY}"
    assert not u.fragment
    q = dict(urllib.parse.parse_qsl(u.query))
    assert set(q) == QUERY_KEYS
    assert q["X-Amz-Algorithm"] == "AWS4-HMAC-SHA256"
    assert q["X-Amz-Credential"] == f"{ACCESS_KEY}/20261225/auto/s3/aws4_request"
    assert q["X-Amz-Date"] == "20261225T063000Z"
    assert q["X-Amz-Expires"] == "3600"
    assert q["X-Amz-SignedHeaders"] == "host"
    assert len(q["X-Amz-Signature"]) == 64 and int(q["X-Amz-Signature"], 16) >= 0
    # The '/' separators in the Credential are percent-encoded in the raw query, as SigV4 requires.
    assert f"X-Amz-Credential={ACCESS_KEY}%2F20261225%2Fauto%2Fs3%2Faws4_request" in u.query
    v = server_verify(url, SECRET_KEY)
    assert v["_region"] == "auto"


def test_only_host_is_signed_so_range_and_client_headers_are_free():
    """ADR-B010 resumable downloads: Android adds `Range: bytes=N-`, `Accept-Encoding: identity` and
    `User-Agent`. None of them is part of the signature, so they cannot invalidate the URL."""
    q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(_r2()).query))
    assert q["X-Amz-SignedHeaders"] == "host"
    assert "X-Amz-Content-Sha256" not in q  # SigV4 default for query auth is UNSIGNED-PAYLOAD


@pytest.mark.parametrize("region", ["auto", "us-east-1"])
def test_r2_region_values_documented_as_accepted(region: str):
    url = _r2(region=region)
    v = server_verify(url, SECRET_KEY)
    assert v["_region"] == region
    assert f"/{region}/s3/aws4_request" in v["X-Amz-Credential"]


def test_r2_signature_depends_on_region_value():
    """`auto` and `us-east-1` produce different signatures: the region used by the API must match the one R2
    expects. R2 documents both as accepted; ROVA should use `auto`."""
    assert _r2(region="auto") != _r2(region="us-east-1")


def test_r2_endpoint_trailing_slash_is_equivalent():
    assert _r2(endpoint=R2_ENDPOINT + "/") == _r2()


def test_r2_eu_jurisdiction_endpoint_is_path_style():
    url = _r2(endpoint=f"https://{ACCOUNT_ID}.eu.r2.cloudflarestorage.com")
    u = urllib.parse.urlsplit(url)
    assert u.netloc == f"{ACCOUNT_ID}.eu.r2.cloudflarestorage.com"
    assert u.path == f"/{BUCKET}/{KEY}"
    server_verify(url, SECRET_KEY)


def test_r2_virtual_hosted_endpoint_puts_key_at_root():
    """R2 SDK examples also show `https://<bucket>.<ACCOUNT_ID>.r2.cloudflarestorage.com/<key>`."""
    url = _r2(endpoint=f"https://{BUCKET}.{ACCOUNT_ID}.r2.cloudflarestorage.com")
    u = urllib.parse.urlsplit(url)
    assert u.netloc == f"{BUCKET}.{ACCOUNT_ID}.r2.cloudflarestorage.com"
    assert u.path == f"/{KEY}"
    expected = reference_presign(
        host=u.netloc, path=f"/{KEY}", access=ACCESS_KEY, secret=SECRET_KEY, region="auto", when=NOW, expires=3600
    )
    assert url == expected


@pytest.mark.parametrize(
    "key",
    [
        "maps/_shared/028c18f713ba/glyphs.zip",
        "maps/north-goa/v12/terrain.pmtiles",
        "maps/goa/v1/style-light.json",
        "A.b_c-d/0",
    ],
)
def test_every_storage_key_shape_verifies(key: str):
    """storage.validate_key allows [A-Za-z0-9._/-] only; all of these are unreserved or '/', so the canonical
    URI equals the raw key and no double-encoding question arises."""
    storage.validate_key(key)
    url = _r2(key=key)
    assert urllib.parse.urlsplit(url).path == f"/{BUCKET}/{key}"
    server_verify(url, SECRET_KEY)


def test_default_ttl_is_within_r2_presign_limit():
    default = config.Settings.model_fields["download_url_ttl_seconds"].default
    assert default == 3600
    assert 1 <= default <= R2_MAX_EXPIRES


def test_signed_download_with_r2_environment(monkeypatch: pytest.MonkeyPatch):
    """The documented R2 configuration, read through Settings exactly as the API does."""
    env = {
        "ROVA_STORAGE_BACKEND": "s3",
        "ROVA_S3_ENDPOINT_URL": R2_ENDPOINT,
        "ROVA_S3_REGION": "auto",
        "ROVA_S3_BUCKET": BUCKET,
        "ROVA_S3_ACCESS_KEY_ID": ACCESS_KEY,
        "ROVA_S3_SECRET_ACCESS_KEY": SECRET_KEY,
        "ROVA_DOWNLOAD_URL_TTL_SECONDS": "3600",
    }
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    config.get_settings.cache_clear()
    try:
        before = datetime.now(UTC).replace(microsecond=0)
        su = storage.signed_download(KEY)
        after = datetime.now(UTC)
    finally:
        config.get_settings.cache_clear()
    u = urllib.parse.urlsplit(su.url)
    assert u.netloc == f"{ACCOUNT_ID}.r2.cloudflarestorage.com"
    assert u.path == f"/{BUCKET}/{KEY}"
    v = server_verify(su.url, SECRET_KEY)
    assert v["_region"] == "auto" and v["X-Amz-Expires"] == "3600"
    signed_at = datetime.strptime(v["X-Amz-Date"], "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)
    assert before <= signed_at <= after
    assert signed_at + timedelta(seconds=3600) <= su.expires_at <= after + timedelta(seconds=3601)


# --- Configuration fixes F1-F4 (docs/backend/R2_STORAGE_EVALUATION.md section 4) ---------------------------

S3_ENV = (
    "ROVA_STORAGE_BACKEND",
    "ROVA_S3_BUCKET",
    "ROVA_S3_ENDPOINT_URL",
    "ROVA_S3_REGION",
    "ROVA_S3_ACCESS_KEY_ID",
    "ROVA_S3_SECRET_ACCESS_KEY",
    "ROVA_DOWNLOAD_URL_TTL_SECONDS",
)
S3_NAMES = {name for name in S3_ENV if name.startswith("ROVA_S3_")}


def _clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in S3_ENV:
        monkeypatch.delenv(name, raising=False)


def _r2_settings(**overrides: object) -> config.Settings:
    values: dict[str, object] = dict(
        storage_backend="s3",
        s3_endpoint_url=R2_ENDPOINT,
        s3_region="auto",
        s3_bucket=BUCKET,
        s3_access_key_id=ACCESS_KEY,
        s3_secret_access_key=SECRET_KEY,
    )
    values.update(overrides)
    return config.Settings(_env_file=None, **values)  # type: ignore[arg-type]


def test_f1_s3_credentials_in_env_file_are_used(tmp_path, monkeypatch: pytest.MonkeyPatch):
    """F1: the access key pair is read through Settings, so a backend/.env file works like the process env."""
    _clean_env(monkeypatch)
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                "ROVA_STORAGE_BACKEND=s3",
                f"ROVA_S3_ENDPOINT_URL={R2_ENDPOINT}",
                "ROVA_S3_REGION=auto",
                f"ROVA_S3_BUCKET={BUCKET}",
                f"ROVA_S3_ACCESS_KEY_ID={ACCESS_KEY}",
                f"ROVA_S3_SECRET_ACCESS_KEY={SECRET_KEY}",
            ]
        )
        + "\n"
    )
    s = config.Settings(_env_file=env_file)
    assert s.s3_access_key_id.get_secret_value() == ACCESS_KEY
    assert s.s3_secret_access_key.get_secret_value() == SECRET_KEY
    assert not S3_NAMES & set(s.missing_dependencies().get("maps", []))
    monkeypatch.setattr(storage, "get_settings", lambda: s)
    v = server_verify(storage.signed_download(KEY).url, SECRET_KEY)
    assert v["_access"] == ACCESS_KEY and v["_region"] == "auto"


def test_f1_s3_credentials_are_secret_values():
    s = _r2_settings()
    assert isinstance(s.s3_access_key_id, SecretStr)
    assert isinstance(s.s3_secret_access_key, SecretStr)
    assert SECRET_KEY not in repr(s) and ACCESS_KEY not in repr(s)


@pytest.mark.parametrize("ttl", [0, R2_MAX_EXPIRES + 1, 10 * R2_MAX_EXPIRES])
def test_f2_download_ttl_outside_presign_limit_is_rejected(ttl: int, monkeypatch: pytest.MonkeyPatch):
    _clean_env(monkeypatch)
    with pytest.raises(ValidationError, match="download_url_ttl_seconds"):
        config.Settings(_env_file=None, download_url_ttl_seconds=ttl)
    monkeypatch.setenv("ROVA_DOWNLOAD_URL_TTL_SECONDS", str(ttl))
    with pytest.raises(ValidationError, match="download_url_ttl_seconds"):
        config.Settings(_env_file=None)


def test_f2_download_ttl_at_presign_limit_is_accepted():
    s = _r2_settings(download_url_ttl_seconds=R2_MAX_EXPIRES)
    assert s.download_url_ttl_seconds == R2_MAX_EXPIRES
    url = _r2(ttl=R2_MAX_EXPIRES)
    assert server_verify(url, SECRET_KEY)["X-Amz-Expires"] == str(R2_MAX_EXPIRES)


def test_f3_diagnostics_list_missing_s3_settings(monkeypatch: pytest.MonkeyPatch):
    _clean_env(monkeypatch)
    bare = config.Settings(_env_file=None, storage_backend="s3")
    assert S3_NAMES <= set(bare.missing_dependencies()["maps"])
    partial = _r2_settings(s3_access_key_id="", s3_bucket=None)
    assert S3_NAMES & set(partial.missing_dependencies()["maps"]) == {"ROVA_S3_ACCESS_KEY_ID", "ROVA_S3_BUCKET"}
    complete = _r2_settings()
    assert not S3_NAMES & set(complete.missing_dependencies().get("maps", []))
    # AWS S3 may omit the endpoint (derived from bucket + region).
    aws = _r2_settings(s3_endpoint_url=None, s3_region="ap-south-1")
    assert not S3_NAMES & set(aws.missing_dependencies().get("maps", []))
    local = config.Settings(_env_file=None, storage_backend="local")
    assert not S3_NAMES & set(local.missing_dependencies().get("maps", []))


@pytest.mark.parametrize("region", ["auto", "AUTO", " auto "])
def test_f4_region_auto_requires_explicit_endpoint(region: str, monkeypatch: pytest.MonkeyPatch):
    _clean_env(monkeypatch)
    with pytest.raises(ValidationError, match="ROVA_S3_ENDPOINT_URL"):
        _r2_settings(s3_region=region, s3_endpoint_url=None)
    with pytest.raises(ValidationError, match="ROVA_S3_ENDPOINT_URL"):
        _r2_settings(s3_region=region, s3_endpoint_url="  ")


def test_f4_presign_never_builds_amazonaws_host_for_region_auto(monkeypatch: pytest.MonkeyPatch):
    _clean_env(monkeypatch)
    monkeypatch.setattr(storage, "get_settings", lambda: config.Settings(_env_file=None))
    with pytest.raises(ApiError) as err:
        _r2(endpoint=None)
    assert err.value.status == 503 and err.value.code == "object_storage_not_configured"
    aws = urllib.parse.urlsplit(_r2(endpoint=None, region="ap-south-1"))
    assert aws.netloc == f"{BUCKET}.s3.ap-south-1.amazonaws.com" and aws.path == f"/{KEY}"
