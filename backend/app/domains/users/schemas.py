from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import Field, field_validator

from app.core.schemas import ApiModel

ConsentPurpose = Literal["location_contribution", "community_sharing", "crowd_alerts", "push_notifications"]


class Preferences(ApiModel):
    travel_theme: Literal["beach", "mountain"] | None = Field(
        description="Beach or Mountain theme chosen at setup; null until chosen."
    )
    appearance: Literal["light", "dark", "system"]
    locale: str | None = Field(description="BCP 47 language tag, e.g. 'en-IN'.")
    distance_unit: Literal["km", "mi"]
    updated_at: datetime


class PreferencesUpdate(ApiModel):
    travel_theme: Literal["beach", "mountain"] | None = None
    appearance: Literal["light", "dark", "system"] | None = None
    locale: str | None = Field(default=None, pattern=r"^[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*$", max_length=35)
    distance_unit: Literal["km", "mi"] | None = None


class Consent(ApiModel):
    purpose: ConsentPurpose
    granted: bool
    policy_version: str | None
    updated_at: datetime | None


class ConsentUpdate(ApiModel):
    granted: bool
    policy_version: str = Field(
        min_length=1, max_length=32, description="Version of the privacy text the user was shown."
    )


class Me(ApiModel):
    id: uuid.UUID
    display_name: str | None
    email: str | None = Field(description="From the verified Google identity; display only.")
    setup_required: bool = Field(description="True until a display name has been set (Name setup screen).")
    onboarding_completed_at: datetime | None
    created_at: datetime
    roles: list[Literal["admin", "reviewer"]]
    is_creator: bool
    preferences: Preferences
    consents: list[Consent]


class MeUpdate(ApiModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=60)
    onboarding_completed: bool | None = None

    @field_validator("display_name")
    @classmethod
    def _clean(cls, v: str | None) -> str | None:
        if v is None:
            return v
        v = " ".join(v.split())
        if not v or any(ord(c) < 32 for c in v):
            raise ValueError("display_name must contain visible characters")
        return v


class DeleteAccountRequest(ApiModel):
    confirm: Literal["DELETE"] = Field(description="Must be the literal string DELETE.")


class DataExport(ApiModel):
    generated_at: datetime
    data: dict[str, Any]
