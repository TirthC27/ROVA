from __future__ import annotations

from datetime import datetime

from pydantic import Field

from app.core.schemas import ApiModel
from app.domains.users.schemas import Me


class GoogleSignInRequest(ApiModel):
    id_token: str = Field(
        min_length=20, max_length=4096, description="Google ID token from Android Credential Manager (single use)."
    )
    device_label: str | None = Field(
        default=None, max_length=100, description="Optional user-visible device name, e.g. 'Pixel 9'."
    )


class RefreshRequest(ApiModel):
    refresh_token: str = Field(min_length=20, max_length=200)


class TokenPair(ApiModel):
    token_type: str = Field(default="Bearer")
    access_token: str
    access_expires_at: datetime
    refresh_token: str = Field(description="Opaque, single use. Rotated on every refresh; store securely.")
    refresh_expires_at: datetime


class SignInResponse(TokenPair):
    is_new_user: bool
    user: Me
