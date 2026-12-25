"""Object delivery for map packages.

* `local`: files under ROVA_LOCAL_STORAGE_DIR served by GET /api/v1/maps/files/{token} (HTTP Range supported,
  so downloads are resumable). Tokens are HMAC-signed, expiring and bound to a storage key.
* `s3`: any S3-compatible store (AWS S3, Cloudflare R2, MinIO). Presigned GET URLs (SigV4, query auth);
  S3 serves Range requests natively. Implemented without boto3 to keep the dependency set small.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import time
import urllib.parse
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from app.core.config import get_settings
from app.core.errors import ApiError, not_configured

_KEY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,480}$")


def validate_key(key: str) -> str:
    if not _KEY_RE.match(key) or ".." in key.split("/"):
        raise ApiError(422, "invalid_storage_key", "Invalid storage key.")
    return key


@dataclass(frozen=True)
class SignedUrl:
    url: str
    expires_at: datetime


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _download_key() -> bytes:
    k = get_settings().download_signing_key.get_secret_value()
    if len(k) < 32:
        raise not_configured("map_downloads")
    return k.encode()


def local_token(storage_key: str, ttl: int) -> tuple[str, int]:
    exp = int(time.time()) + ttl
    payload = _b64(json.dumps({"k": storage_key, "e": exp}, separators=(",", ":")).encode())
    sig = _b64(hmac.new(_download_key(), payload.encode(), hashlib.sha256).digest())
    return f"{payload}.{sig}", exp


def verify_local_token(token: str) -> str:
    try:
        payload, sig = token.split(".", 1)
        expected = _b64(hmac.new(_download_key(), payload.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, expected):
            raise ValueError
        data = json.loads(_unb64(payload))
    except (ValueError, json.JSONDecodeError) as exc:
        raise ApiError(403, "invalid_download_token", "The download link is invalid.") from exc
    if int(data["e"]) < time.time():
        raise ApiError(403, "download_link_expired", "The download link has expired. Request a new manifest.")
    return validate_key(str(data["k"]))


def local_path(storage_key: str) -> Path:
    base = Path(get_settings().local_storage_dir).resolve()
    p = (base / validate_key(storage_key)).resolve()
    if base not in p.parents:
        raise ApiError(403, "invalid_storage_key", "Invalid storage key.")
    return p


def s3_presign(
    storage_key: str,
    ttl: int,
    *,
    now: datetime | None = None,
    access_key: str | None = None,
    secret_key: str | None = None,
    region: str | None = None,
    endpoint: str | None = None,
    bucket: str | None = None,
) -> str:
    s = get_settings()
    access_key = access_key or s.s3_access_key_id.get_secret_value()
    secret_key = secret_key or s.s3_secret_access_key.get_secret_value()
    region = region or s.s3_region
    bucket = bucket or s.s3_bucket
    endpoint = endpoint or s.s3_endpoint_url
    if not endpoint and bucket and region and region.strip().lower() != "auto":
        # AWS S3 virtual-hosted endpoint. Region "auto" is Cloudflare R2, which has no derivable endpoint.
        endpoint = f"https://{bucket}.s3.{region}.amazonaws.com"
    if not (access_key and secret_key and region and bucket and endpoint):
        raise not_configured("object_storage")
    now = now or datetime.now(UTC)
    amz_date = now.strftime("%Y%m%dT%H%M%SZ")
    date = now.strftime("%Y%m%d")
    parsed = urllib.parse.urlparse(endpoint)
    host = parsed.netloc
    # Virtual-hosted endpoints already contain the bucket; path-style endpoints (R2/MinIO) need it in the path.
    path_prefix = "" if host.startswith(f"{bucket}.") else f"/{bucket}"
    canonical_uri = f"{path_prefix}/" + urllib.parse.quote(storage_key, safe="/~")
    scope = f"{date}/{region}/s3/aws4_request"
    params = {
        "X-Amz-Algorithm": "AWS4-HMAC-SHA256",
        "X-Amz-Credential": f"{access_key}/{scope}",
        "X-Amz-Date": amz_date,
        "X-Amz-Expires": str(ttl),
        "X-Amz-SignedHeaders": "host",
    }
    qs = "&".join(
        f"{urllib.parse.quote(k, safe='~')}={urllib.parse.quote(v, safe='~')}" for k, v in sorted(params.items())
    )
    canonical = "\n".join(["GET", canonical_uri, qs, f"host:{host}\n", "host", "UNSIGNED-PAYLOAD"])
    to_sign = "\n".join(["AWS4-HMAC-SHA256", amz_date, scope, hashlib.sha256(canonical.encode()).hexdigest()])

    def h(key: bytes, msg: str) -> bytes:
        return hmac.new(key, msg.encode(), hashlib.sha256).digest()

    k = h(h(h(h(("AWS4" + secret_key).encode(), date), region), "s3"), "aws4_request")
    sig = hmac.new(k, to_sign.encode(), hashlib.sha256).hexdigest()
    return f"{parsed.scheme}://{host}{canonical_uri}?{qs}&X-Amz-Signature={sig}"


def signed_download(storage_key: str) -> SignedUrl:
    s = get_settings()
    ttl = s.download_url_ttl_seconds
    if s.storage_backend == "local":
        token, exp = local_token(storage_key, ttl)
        return SignedUrl(f"{s.api_base_url.rstrip('/')}/api/v1/maps/files/{token}", datetime.fromtimestamp(exp, UTC))
    return SignedUrl(s3_presign(storage_key, ttl), datetime.now(UTC) + timedelta(seconds=ttl))
