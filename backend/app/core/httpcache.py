"""JSON response compression and conditional requests (batch 3, ADR-B043).

One pure-ASGI middleware, applied only to `application/json` (and `+json`) responses that are complete in one body
message, which is how FastAPI sends them. Everything else (map packages, photos, Range responses, responses that
already carry Content-Encoding such as geofence cells) passes through untouched.

* **ETag / 304.** A route opts in by setting `Cache-Control` and no `ETag`. The middleware sets a weak ETag over the
  identity body and answers a matching `If-None-Match` with 304 and no body. Weak, because the same content can be
  sent gzip-encoded or not. The handler still runs, so a 304 saves transfer and client parsing, not server CPU.
* **gzip.** Level 1 above 1,024 bytes when the client accepts gzip (OkHttp does by default). Measured on real ROVA
  responses: level 1 removes 80-90 % of the bytes at a third of level 6's CPU (BATCH3 § 4); Starlette's default
  level 9 costs 2-4x more CPU for about 1 % fewer bytes.
"""

from __future__ import annotations

import gzip
import hashlib

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core import metrics

MIN_SIZE = 1024
LEVEL = 1


def accepts_gzip(accept_encoding: str) -> bool:
    for item in accept_encoding.lower().split(","):
        coding, _, params = item.partition(";")
        if coding.strip() == "gzip":
            return params.replace(" ", "") not in ("q=0", "q=0.0", "q=0.00", "q=0.000")
    return False


def _is_json(content_type: str) -> bool:
    media = content_type.partition(";")[0].strip().lower()
    return media == "application/json" or media.endswith("+json")


def weak_etag(body: bytes) -> str:
    return f'W/"{hashlib.sha256(body).hexdigest()[:32]}"'


def etag_matches(if_none_match: str, etag: str) -> bool:
    opaque = etag.removeprefix("W/")
    return any(t.strip() == "*" or t.strip().removeprefix("W/") == opaque for t in if_none_match.split(","))


class ResponseOptimizer:
    def __init__(self, app: ASGIApp, minimum_size: int = MIN_SIZE, level: int = LEVEL) -> None:
        self.app, self.minimum_size, self.level = app, minimum_size, level

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope.get("method") not in ("GET", "POST", "PUT", "PATCH", "DELETE"):
            await self.app(scope, receive, send)
            return
        req = Headers(scope=scope)
        gzip_ok = accepts_gzip(req.get("accept-encoding", ""))
        if_none_match = req.get("if-none-match") if scope["method"] == "GET" else None
        start: Message | None = None
        chunks: list[bytes] = []
        passthrough = False

        async def wrapped(message: Message) -> None:
            nonlocal start, passthrough
            if message["type"] == "http.response.start":
                h = Headers(raw=message.get("headers", []))
                passthrough = (
                    not _is_json(h.get("content-type", ""))
                    or "content-encoding" in h
                    or message["status"] == 206
                    or message["status"] < 200
                )
                if passthrough:
                    await send(message)
                else:
                    start = message
                return
            if passthrough or message["type"] != "http.response.body":
                await send(message)
                return
            chunks.append(message.get("body", b""))
            if message.get("more_body", False):
                return
            assert start is not None
            await self._finish(start, b"".join(chunks), send, gzip_ok, if_none_match)

        await self.app(scope, receive, wrapped)

    async def _finish(self, start: Message, body: bytes, send: Send, gzip_ok: bool, if_none_match: str | None) -> None:
        headers = MutableHeaders(raw=list(start.get("headers", [])))
        status = start["status"]
        if status == 200 and "cache-control" in headers and "etag" not in headers:
            headers["ETag"] = weak_etag(body)
            if if_none_match and etag_matches(if_none_match, headers["ETag"]):
                metrics.registry.inc("http_304")
                del headers["content-length"]
                if "content-type" in headers:
                    del headers["content-type"]
                await send({"type": "http.response.start", "status": 304, "headers": headers.raw})
                await send({"type": "http.response.body", "body": b""})
                return
        if "accept-encoding" not in headers.get("vary", "").lower():
            headers.add_vary_header("Accept-Encoding")
        if gzip_ok and len(body) >= self.minimum_size:
            compressed = gzip.compress(body, self.level, mtime=0)
            metrics.registry.inc("gzip_responses")
            metrics.registry.inc("gzip_bytes_in", len(body))
            metrics.registry.inc("gzip_bytes_out", len(compressed))
            body = compressed
            headers["Content-Encoding"] = "gzip"
            etag = headers.get("etag")
            if etag and not etag.startswith("W/"):
                headers["ETag"] = "W/" + etag  # strong validators are per representation
        headers["Content-Length"] = str(len(body))
        await send({"type": "http.response.start", "status": status, "headers": headers.raw})
        await send({"type": "http.response.body", "body": body})
