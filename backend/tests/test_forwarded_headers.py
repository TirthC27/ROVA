"""DEF-03: forwarded headers are believed only from configured proxies, so they cannot bypass per-IP limits.

The app is wrapped exactly as `uvicorn` wraps it for the container command: proxy headers on, trusted peers taken
from FORWARDED_ALLOW_IPS."""

from __future__ import annotations

import re
import uuid
from pathlib import Path

import httpx
import pytest
import uvicorn

from app.core.config import get_settings
from app.main import app

DOCKERFILE = (Path(__file__).resolve().parents[1] / "Dockerfile").read_text()
PROXY = "10.0.0.5"


def image_default() -> str:
    return re.search(r'^ENV FORWARDED_ALLOW_IPS="([^"]*)"$', DOCKERFILE, re.MULTILINE).group(1)


async def statuses(monkeypatch, allow: str, peer: str, forwarded: list[str]) -> list[int]:  # noqa: ANN001
    monkeypatch.setenv("FORWARDED_ALLOW_IPS", allow)
    config = uvicorn.Config(app, log_config=None, lifespan="off")
    config.load()
    transport = httpx.ASGITransport(app=config.loaded_app, client=(peer, 40000))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        params = {"destination_id": str(uuid.uuid4())}
        return [
            (await c.get("/api/v1/crowds/presence", params=params, headers={"X-Forwarded-For": f})).status_code
            for f in forwarded
        ]


@pytest.fixture(autouse=True)
def two_reads_per_ip(monkeypatch):  # noqa: ANN001, ANN201
    monkeypatch.setattr(get_settings(), "presence_read_rate_per_hour", 2)


def test_the_image_trusts_no_proxy_by_default():
    command = DOCKERFILE.split("\nCMD ")[1]
    assert image_default() == "" and "--forwarded-allow-ips" not in command


@pytest.mark.parametrize("peer", ["203.0.113.9", "127.0.0.1", PROXY])
async def test_without_a_trusted_proxy_forged_headers_are_ignored(monkeypatch, peer):  # noqa: ANN001
    got = await statuses(monkeypatch, image_default(), peer, ["1.1.1.1", "2.2.2.2", "3.3.3.3", "4.4.4.4"])
    assert got[2:] == [429, 429] and 429 not in got[:2]


async def test_a_direct_caller_cannot_forge_past_a_configured_proxy(monkeypatch):  # noqa: ANN001
    got = await statuses(monkeypatch, PROXY, "203.0.113.9", ["1.1.1.1", "2.2.2.2", "3.3.3.3"])
    assert got[2] == 429 and 429 not in got[:2]


@pytest.mark.parametrize("allow", [PROXY, "10.0.0.0/24"])
async def test_behind_a_trusted_proxy_each_client_has_its_own_limit(monkeypatch, allow):  # noqa: ANN001
    got = await statuses(monkeypatch, allow, PROXY, ["1.1.1.1", "1.1.1.1", "2.2.2.2", "2.2.2.2"])
    assert 429 not in got
    # The proxy appends the address it saw; whatever the client wrote before it does not count.
    got = await statuses(monkeypatch, allow, PROXY, ["9.9.9.1, 3.3.3.3", "9.9.9.2, 3.3.3.3", "9.9.9.3, 3.3.3.3"])
    assert got[2] == 429 and 429 not in got[:2]
