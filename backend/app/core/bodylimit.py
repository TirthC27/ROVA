"""Request body size limits (Sprint 4.5 E-03).

Pure ASGI, no new infrastructure. JSON routes accept `api_max_body_bytes`. The photo upload route accepts the
media limit plus a multipart allowance, so legitimate uploads still work. A declared Content-Length above the
limit is refused before the body is read. A body without Content-Length is counted while it streams.
"""

from __future__ import annotations

import json

from starlette.types import ASGIApp, Message, Receive, Scope, Send

MULTIPART_ALLOWANCE = 64 * 1024  # boundaries and part headers around the image bytes
MEDIA_PATH_SUFFIX = "/media"


def limit_for(path: str, method: str, api_max: int, media_max: int) -> int:
    """The body limit for one request. Only the photo upload (POST .../media) gets the larger limit."""
    if method == "POST" and path.rstrip("/").endswith(MEDIA_PATH_SUFFIX):
        return media_max + MULTIPART_ALLOWANCE
    return api_max


class BodyLimitMiddleware:
    def __init__(self, app: ASGIApp, api_max_bytes: int, media_max_bytes: int) -> None:
        self.app = app
        self.api_max = api_max_bytes
        self.media_max = media_max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        limit = limit_for(scope.get("path", ""), scope.get("method", "GET"), self.api_max, self.media_max)
        headers = dict(scope.get("headers") or [])
        declared = headers.get(b"content-length")
        if declared is not None:
            try:
                too_big = int(declared) > limit
            except ValueError:
                too_big = True
            if too_big:
                await _reject(send)
                return

        seen = 0
        rejected = False

        async def counting_receive() -> Message:
            nonlocal seen, rejected
            message = await receive()
            if message["type"] == "http.request":
                seen += len(message.get("body", b""))
                if seen > limit:
                    rejected = True
                    raise _TooLarge()
            return message

        async def guarded_send(message: Message) -> None:
            # Once the body is over the limit, nothing the application sends (including its 500 handler) is
            # forwarded: the 413 below is the only response.
            if not rejected:
                await send(message)

        try:
            await self.app(scope, counting_receive, guarded_send)
        except _TooLarge:
            pass
        if rejected:
            await _reject(send)


class _TooLarge(Exception):
    pass


async def _reject(send: Send) -> None:
    body = json.dumps(
        {"code": "payload_too_large", "message": "The request body is larger than this endpoint accepts."}
    ).encode()
    await send(
        {
            "type": "http.response.start",
            "status": 413,
            "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())],
        }
    )
    await send({"type": "http.response.body", "body": body})
