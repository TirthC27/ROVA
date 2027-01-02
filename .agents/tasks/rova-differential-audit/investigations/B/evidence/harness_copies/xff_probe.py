"""Agent J: does uvicorn's ProxyHeadersMiddleware, configured as in backend/Dockerfile (--proxy-headers
--forwarded-allow-ips=*), let a client choose request.client.host via X-Forwarded-For? No network, no app code:
the middleware wraps a stub ASGI app and is called directly. Prints a JSON observation."""

from __future__ import annotations

import asyncio
import json
from importlib.metadata import version

from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware


async def main() -> None:
    seen: dict[str, object] = {}

    async def app(scope, receive, send):  # noqa: ANN001
        seen["client"] = scope.get("client")

    mw = ProxyHeadersMiddleware(app, trusted_hosts="*")
    scope = {
        "type": "http",
        "scheme": "http",
        "client": ("10.0.0.5", 5000),  # the real peer (e.g. a load balancer or the attacker itself)
        "headers": [(b"x-forwarded-for", b"203.0.113.77, 10.0.0.5")],  # first entry chosen by the client
    }
    await mw(scope, None, None)
    print(json.dumps({"uvicorn": version("uvicorn"), "peer": "10.0.0.5", "forged_first_xff": "203.0.113.77",
                      "request_client_host": seen["client"][0] if seen.get("client") else None}))


asyncio.run(main())
