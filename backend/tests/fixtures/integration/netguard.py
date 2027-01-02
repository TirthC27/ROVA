"""A network guard for the test process: only loopback (the test database) is reachable.

Name resolution, socket connects and both httpx network transports are patched. Every refused destination is
recorded, so a test can prove that nothing tried to leave the process. The in-process ASGI client and
`httpx.MockTransport` do not use these paths."""

from __future__ import annotations

import ipaddress
import socket
from collections.abc import Iterator
from dataclasses import dataclass, field

import httpx
import pytest


@dataclass
class Guard:
    attempts: list[str] = field(default_factory=list)  # destinations that were refused
    escaped: list[str] = field(default_factory=list)  # requests to BestTime that reached a real transport

    @property
    def besttime_attempts(self) -> list[str]:
        return [a for a in self.attempts if "besttime" in a.lower()]


def _local(host: object) -> bool:
    if host is None:
        return True
    name = host.decode(errors="replace") if isinstance(host, bytes) else str(host)
    if name in ("", "localhost"):
        return True
    try:
        return ipaddress.ip_address(name.split("%")[0]).is_loopback
    except ValueError:
        return False


@pytest.fixture(autouse=True)
def netguard(monkeypatch: pytest.MonkeyPatch) -> Iterator[Guard]:
    guard = Guard()
    real_getaddrinfo = socket.getaddrinfo
    real_connect, real_connect_ex = socket.socket.connect, socket.socket.connect_ex
    real_send = httpx.AsyncHTTPTransport.handle_async_request
    real_sync_send = httpx.HTTPTransport.handle_request

    def refuse(host: object) -> None:
        if not _local(host):
            guard.attempts.append(host.decode() if isinstance(host, bytes) else str(host))
            raise OSError("outbound network is blocked in tests")

    def getaddrinfo(host, *args, **kwargs):  # noqa: ANN001, ANN002, ANN003, ANN202
        refuse(host)
        return real_getaddrinfo(host, *args, **kwargs)

    def check(sock: socket.socket, address: object) -> None:
        if sock.family in (socket.AF_INET, socket.AF_INET6):
            refuse(address[0])  # type: ignore[index]

    def connect(self, address):  # noqa: ANN001, ANN202
        check(self, address)
        return real_connect(self, address)

    def connect_ex(self, address):  # noqa: ANN001, ANN202
        check(self, address)
        return real_connect_ex(self, address)

    def refuse_request(request: httpx.Request) -> None:
        if not _local(request.url.host):
            guard.attempts.append(request.url.host)
            raise httpx.ConnectError("outbound network is blocked in tests", request=request)
        if "besttime" in request.url.host.lower():
            guard.escaped.append(request.url.host)

    async def send(self, request):  # noqa: ANN001, ANN202
        refuse_request(request)
        return await real_send(self, request)

    def sync_send(self, request):  # noqa: ANN001, ANN202
        refuse_request(request)
        return real_sync_send(self, request)

    monkeypatch.setattr(socket, "getaddrinfo", getaddrinfo)
    monkeypatch.setattr(socket.socket, "connect", connect)
    monkeypatch.setattr(socket.socket, "connect_ex", connect_ex)
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", send)
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", sync_send)
    yield guard
    assert not guard.attempts, f"outbound network was attempted: {sorted(set(guard.attempts))}"
    assert not guard.escaped
