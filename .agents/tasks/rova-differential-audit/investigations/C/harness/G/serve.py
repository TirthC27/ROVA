"""Agent G audit harness: start the audited FastAPI app with uvicorn on 127.0.0.1 only. NOT application code.

Google sign-in verification is pointed at a JWKS generated for this run through the backend's own test hook
(app.domains.auth.google.set_jwks), exactly as tests/conftest.py does. Every other provider stays disabled by the
environment that TMP/tools/audit_run.sh builds (BestTime off with empty keys and a dead base URL, no FCM/Play/S3).
"""

from __future__ import annotations

import json
import os

import jwt
import uvicorn

from app.core.errors import unauthorized
from app.domains.auth import google


class StaticJwks(google.JwksCache):
    def __init__(self, jwk: dict) -> None:
        super().__init__("audit-g://jwks")
        self._key = jwt.PyJWK.from_dict(jwk)
        self._kid = jwk["kid"]

    async def get(self, kid: str) -> jwt.PyJWK:
        if kid != self._kid:
            raise unauthorized("invalid_id_token", "unknown kid")
        return self._key


with open(os.environ["AUDIT_G_JWKS"]) as fh:
    google.set_jwks(StaticJwks(json.load(fh)))

from app.main import app  # noqa: E402

uvicorn.run(app, host="127.0.0.1", port=int(os.environ["AUDIT_G_PORT"]), log_level="warning", access_log=False)
