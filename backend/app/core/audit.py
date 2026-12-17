from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import AuditEvent

_SENSITIVE = {
    "lat",
    "lon",
    "latitude",
    "longitude",
    "email",
    "token",
    "purchase_token",
    "id_token",
    "refresh_token",
    "contact_email",
}


def redact(details: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in details.items():
        if k.lower() in _SENSITIVE:
            out[k] = "[redacted]"
        elif isinstance(v, dict):
            out[k] = redact(v)
        else:
            out[k] = v
    return out


def record(
    session: AsyncSession,
    *,
    actor_type: str,
    actor_id: object | None,
    action: str,
    target_type: str | None = None,
    target_id: object | None = None,
    request_id: str | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    session.add(
        AuditEvent(
            actor_type=actor_type,
            actor_id=str(actor_id) if actor_id else None,
            action=action,
            target_type=target_type,
            target_id=str(target_id) if target_id else None,
            request_id=request_id,
            details=redact(details or {}),
        )
    )
