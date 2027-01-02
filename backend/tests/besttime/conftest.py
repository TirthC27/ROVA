"""Every test in this package fails if anything tries to reach BestTime over the network. Tests replace the client
(`service.set_client`) or give it an in-memory transport, so a recorded attempt means a real call escaped."""

from __future__ import annotations

import socket

import httpx
import pytest


@pytest.fixture(autouse=True)
def besttime_network(monkeypatch):  # noqa: ANN001, ANN201
    attempts: list[str] = []
    real_getaddrinfo = socket.getaddrinfo
    real_send = httpx.AsyncHTTPTransport.handle_async_request
    real_sync_send = httpx.HTTPTransport.handle_request

    def blocked(host: object) -> bool:
        name = host.decode(errors="replace") if isinstance(host, bytes) else str(host)
        if "besttime" not in name.lower():
            return False
        attempts.append(name)
        return True

    def getaddrinfo(host, *args, **kwargs):  # noqa: ANN001, ANN002, ANN003, ANN202
        if blocked(host):
            raise OSError("real BestTime traffic is blocked in tests")
        return real_getaddrinfo(host, *args, **kwargs)

    async def send(self, request):  # noqa: ANN001, ANN202
        if blocked(request.url.host):
            raise httpx.ConnectError("real BestTime traffic is blocked in tests", request=request)
        return await real_send(self, request)

    def sync_send(self, request):  # noqa: ANN001, ANN202
        if blocked(request.url.host):
            raise httpx.ConnectError("real BestTime traffic is blocked in tests", request=request)
        return real_sync_send(self, request)

    monkeypatch.setattr(socket, "getaddrinfo", getaddrinfo)
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", send)
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", sync_send)
    yield attempts
    assert not attempts, f"{len(attempts)} real BestTime network call(s) attempted"
