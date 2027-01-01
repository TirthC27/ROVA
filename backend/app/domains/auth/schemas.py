from __future__ import annotations

from datetime import date, datetime

from pydantic import Field

from app.core.schemas import ApiModel
from app.domains.creators.referrals import ReferralOutcome, RegistrationReferral
from app.domains.users.schemas import Me


class RegistrationDetails(ApiModel):
    """What the registration screen collects. Fields are optional in the schema so that each missing or wrong value
    is answered with its own error code."""

    date_of_birth: str | None = Field(
        default=None,
        max_length=32,
        description="YYYY-MM-DD, required. The server computes eligibility (18+) and does not store the date. Any "
        "age or adult flag sent by a client is ignored.",
    )
    terms_version: str | None = Field(
        default=None,
        max_length=32,
        description="Required: version of the Terms linked beside the registration action (GET /auth/policies).",
    )
    privacy_version: str | None = Field(
        default=None, max_length=32, description="Required: version of the Privacy Policy linked beside the action."
    )


class Registration(RegistrationDetails):
    referral: RegistrationReferral | None = Field(
        default=None, description="Optional referral codes; an invalid one never blocks registration."
    )


class PolicyDocument(ApiModel):
    version: str
    url: str
    effective_date: date | None


class SignUpPolicies(ApiModel):
    terms: PolicyDocument
    privacy: PolicyDocument
    notice: str = Field(description="Approved text to show beside the account creation action, with both links.")
    acceptance_mechanism: str
    minimum_age: int
    age_reference_time_zone: str = Field(description="Age is completed years on today's date in this time zone.")


class RegistrationStatus(ApiModel):
    registration_required: bool = Field(
        description="True for an account without confirmed 18+ eligibility: send POST /auth/registration."
    )
    eligibility_confirmed_at: datetime | None
    terms_version_accepted: str | None = Field(description="Null if this account never accepted Terms in the app.")
    terms_accepted_at: datetime | None


class GoogleSignInRequest(ApiModel):
    id_token: str = Field(
        min_length=20, max_length=4096, description="Google ID token from Android Credential Manager (single use)."
    )
    device_label: str | None = Field(
        default=None, max_length=100, description="Optional user-visible device name, e.g. 'Pixel 9'."
    )
    registration: Registration | None = Field(
        default=None,
        description="Required to create an account (else 422 `registration_required`; resend the same ID token with "
        "it). Ignored for an existing account.",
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
    registration_required: bool = Field(
        default=False,
        description="An existing account without confirmed 18+ eligibility: show the registration step and send "
        "POST /auth/registration.",
    )
    referral: ReferralOutcome | None = Field(
        default=None, description="Result for the codes sent with a new registration; null if none were sent."
    )
