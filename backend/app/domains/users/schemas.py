from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import Field, field_validator

from app.core.schemas import ApiModel

ConsentPurpose = Literal["community_sharing", "crowd_alerts", "push_notifications"]
LocationStatus = Literal["granted", "not_granted", "revoked", "reauthorization_required"]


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


class LocationAuthorization(ApiModel):
    """Single disclosed location authorization covering nearby discovery and anonymised crowd intelligence.
    There is no separate crowd-contribution setting. Venue presence events (POST /crowds/presence) additionally
    require `adult_confirmed`."""

    status: LocationStatus = Field(
        description="granted: authorized under the current disclosure. not_granted: never granted. revoked: "
        "withdrawn. reauthorization_required: granted under an older disclosure; show the current one."
    )
    disclosure_version: str | None = Field(description="Disclosure version the user last accepted (null if never).")
    required_disclosure_version: str | None = Field(
        description="Disclosure version that must be shown and accepted now. Null = not configured on this server; "
        "location authorization cannot be granted."
    )
    purposes: list[Literal["nearby_discovery", "crowd_intelligence"]] = Field(
        description="Purposes covered by the current disclosure."
    )
    crowd_contribution_active: bool = Field(description="True only when status is granted.")
    updated_at: datetime | None
    adult_confirmed: bool = Field(
        default=False,
        description="The user declared being 18 or older under the accepted disclosure. Venue presence "
        "contribution (POST /crowds/presence) requires status `granted` and this flag.",
    )
    consent_generation: int = Field(
        default=1,
        description="Moves forward on each withdrawal (and on withdrawal of the 18+ declaration). Stamp every "
        "presence event with the value read when the observation was made; see POST /crowds/presence.",
    )


class LocationAuthorizationUpdate(ApiModel):
    granted: bool = Field(
        description="true when the user allowed location on the disclosed permission screen and the "
        "OS permission is granted; false when the OS permission was denied or revoked."
    )
    disclosure_version: str = Field(
        min_length=1, max_length=32, description="Version of the disclosure text the user was shown."
    )
    age_18_or_over: bool | None = Field(
        default=None,
        description="The user's own declaration on the disclosure screen. Omitted: the stored value is kept while "
        "the disclosure version is unchanged. Cleared when `granted` is false.",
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
    consents: list[Consent] = Field(description="Optional consents (community sharing, crowd alerts, push).")
    location_authorization: LocationAuthorization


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
