"""The Terms and Privacy documents in force, from configuration. No legal text lives here."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from app.core.config import get_settings
from app.core.errors import ApiError, not_configured

# Approved registration notice; the app shows it beside the account creation action with both links.
NOTICE = "By creating an account, you agree to ROVA's Terms & Conditions and acknowledge our Privacy Policy."
ACCEPTANCE_MECHANISM = "account_creation_notice"
# The demo server needs no legal configuration; live mode has no defaults (config refuses DEMO ids there).
_DEMO_URLS = {"terms": "https://its-rova.app/terms", "privacy": "https://its-rova.app/privacy"}


@dataclass(frozen=True)
class Policy:
    document: str  # 'terms' | 'privacy'
    version: str
    url: str
    effective_date: date | None


def current(document: str) -> Policy | None:
    """The configured document, or None when its URL or version is missing."""
    s = get_settings()
    version, url = getattr(s, f"{document}_version"), getattr(s, f"{document}_url")
    if s.is_demo:
        version, url = version or f"DEMO-{document.upper()}-v1", url or _DEMO_URLS[document]
    if not version or not url:
        return None
    return Policy(document, version, url, getattr(s, f"{document}_effective_date"))


def required() -> tuple[Policy, Policy]:
    """Terms and Privacy, or 503: an account cannot be created without documents to show."""
    terms, privacy = current("terms"), current("privacy")
    if terms is None or privacy is None:
        raise not_configured("registration_policy")
    return terms, privacy


def require_shown(policy: Policy, shown_version: str | None) -> None:
    name = policy.document
    if not shown_version:
        raise ApiError(422, f"{name}_version_required", f"Send the {name} version shown with the registration action.")
    if shown_version != policy.version:
        raise ApiError(
            422,
            f"{name}_version_outdated",
            f"This {name} version is not current. Reload GET /auth/policies and show the current documents.",
        )
