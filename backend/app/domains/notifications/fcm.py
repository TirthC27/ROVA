"""Firebase Cloud Messaging HTTP v1 adapter (requires ROVA_FCM_PROJECT_ID + service account JSON)."""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from typing import Any, Protocol

import httpx

from app.core.config import get_settings


@dataclass(frozen=True)
class SendResult:
    outcome: str  # 'sent' | 'invalid_token' | 'retry' | 'failed'
    message_id: str | None = None
    error: str | None = None


class PushSender(Protocol):
    async def send(self, token: str, title: str, body: str, data: dict[str, str]) -> SendResult: ...


class FcmSender:
    SCOPE = "https://www.googleapis.com/auth/firebase.messaging"

    def __init__(self, project_id: str, service_account_info: dict[str, Any]) -> None:
        from google.oauth2 import service_account

        self.project_id = project_id
        self._creds = service_account.Credentials.from_service_account_info(service_account_info, scopes=[self.SCOPE])

    async def _token(self) -> str:
        if not self._creds.valid:
            from google.auth.transport.requests import Request

            await asyncio.to_thread(self._creds.refresh, Request())
        return str(self._creds.token)

    async def send(self, token: str, title: str, body: str, data: dict[str, str]) -> SendResult:
        msg = {
            "message": {
                "token": token,
                "notification": {"title": title, "body": body},
                "data": data,
                "android": {"priority": "normal"},
            }
        }
        try:
            async with httpx.AsyncClient(timeout=10) as c:
                r = await c.post(
                    f"https://fcm.googleapis.com/v1/projects/{self.project_id}/messages:send",
                    json=msg,
                    headers={"Authorization": f"Bearer {await self._token()}"},
                )
        except httpx.HTTPError as exc:
            return SendResult("retry", error=type(exc).__name__)
        if r.status_code == 200:
            return SendResult("sent", message_id=r.json().get("name"))
        err = ""
        try:
            details = r.json().get("error", {})
            err = details.get("status", "")
            for d in details.get("details", []):
                err = d.get("errorCode", err)
        except ValueError:
            pass
        if r.status_code == 404 or err in ("UNREGISTERED", "INVALID_ARGUMENT", "SENDER_ID_MISMATCH"):
            return SendResult("invalid_token", error=err or str(r.status_code))
        if r.status_code in (429, 500, 502, 503, 504) or err in ("QUOTA_EXCEEDED", "UNAVAILABLE", "INTERNAL"):
            return SendResult("retry", error=err or str(r.status_code))
        return SendResult("failed", error=err or str(r.status_code))


_sender: PushSender | None = None


def get_sender() -> PushSender | None:
    global _sender
    if _sender is None:
        s = get_settings()
        raw = s.fcm_service_account_json.get_secret_value()
        if s.fcm_project_id and raw:
            _sender = FcmSender(s.fcm_project_id, json.loads(raw))
    return _sender


def set_sender(sender: PushSender | None) -> None:
    """Test hook."""
    global _sender
    _sender = sender
