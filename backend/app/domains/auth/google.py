"""Google ID token verification (Android Credential Manager / Sign in with Google).

Checks: RS256 signature against Google's published JWKS, `iss` in the Google issuer set, `aud` in the
approved OAuth client IDs (ROVA_GOOGLE_OAUTH_CLIENT_IDS), `exp`/`iat` present and valid (60 s leeway),
non-empty `sub`. Profile attributes in the token are never trusted for authorization.
"""

from __future__ import annotations

import asyncio
import re
import time
from dataclasses import dataclass
from typing import Any

import httpx
import jwt

from app.core.config import get_settings
from app.core.errors import ApiError, not_configured, unauthorized


@dataclass(frozen=True)
class GoogleIdentity:
    subject: str
    email: str | None
    email_verified: bool
    expires_at: int
    name: str | None


class JwksCache:
    def __init__(self, url: str, min_refresh_interval: float = 60.0) -> None:
        self.url = url
        self._keys: dict[str, jwt.PyJWK] = {}
        self._expires = 0.0
        self._last_fetch = 0.0
        self._lock = asyncio.Lock()
        self._min_interval = min_refresh_interval

    async def _fetch(self) -> None:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(self.url)
            resp.raise_for_status()
        max_age = 3600
        m = re.search(r"max-age=(\d+)", resp.headers.get("cache-control", ""))
        if m:
            max_age = int(m.group(1))
        jwks = resp.json()
        self._keys = {k["kid"]: jwt.PyJWK(k) for k in jwks.get("keys", []) if "kid" in k}
        now = time.monotonic()
        self._expires = now + max_age
        self._last_fetch = now

    async def get(self, kid: str) -> jwt.PyJWK:
        now = time.monotonic()
        if kid in self._keys and now < self._expires:
            return self._keys[kid]
        async with self._lock:
            # Refetch on expiry, or on unknown kid (key rotation) but at most once per min interval.
            if now >= self._expires or (kid not in self._keys and now - self._last_fetch > self._min_interval):
                try:
                    await self._fetch()
                except (httpx.HTTPError, ValueError) as exc:
                    if not self._keys:
                        raise ApiError(
                            503, "identity_provider_unavailable", "Google sign-in is temporarily unavailable."
                        ) from exc
        if kid not in self._keys:
            raise unauthorized("invalid_id_token", "The Google ID token is invalid.")
        return self._keys[kid]


_jwks: JwksCache | None = None


def get_jwks() -> JwksCache:
    global _jwks
    if _jwks is None:
        _jwks = JwksCache(get_settings().google_jwks_url)
    return _jwks


def set_jwks(cache: JwksCache | None) -> None:
    """Test hook: point verification at a locally generated JWKS."""
    global _jwks
    _jwks = cache


async def verify_google_id_token(id_token: str) -> GoogleIdentity:
    s = get_settings()
    if not s.google_oauth_client_ids:
        raise not_configured("google_sign_in")
    invalid = unauthorized("invalid_id_token", "The Google ID token is invalid.")
    try:
        header = jwt.get_unverified_header(id_token)
    except jwt.PyJWTError as exc:
        raise invalid from exc
    if header.get("alg") != "RS256" or not header.get("kid"):
        raise invalid
    key = await get_jwks().get(header["kid"])
    try:
        claims: dict[str, Any] = jwt.decode(
            id_token,
            key=key,
            algorithms=["RS256"],
            audience=s.google_oauth_client_ids,
            options={"require": ["iss", "aud", "exp", "iat", "sub"]},
            leeway=60,
        )
    except jwt.ExpiredSignatureError as exc:
        raise unauthorized("id_token_expired", "The Google ID token has expired.") from exc
    except jwt.PyJWTError as exc:
        raise invalid from exc
    if claims.get("iss") not in s.google_issuers:
        raise invalid
    sub = claims.get("sub")
    if not isinstance(sub, str) or not sub or len(sub) > 255:
        raise invalid
    email = claims.get("email") if isinstance(claims.get("email"), str) else None
    return GoogleIdentity(
        subject=sub,
        email=email,
        email_verified=claims.get("email_verified") is True,
        expires_at=int(claims["exp"]),
        name=None,
    )
