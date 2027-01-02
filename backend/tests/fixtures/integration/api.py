"""API calls whose JSON bodies are validated against the committed contract (contracts/openapi.yaml).

The validation is strict about undeclared fields: an object schema with `properties` accepts no other key, so a
field the backend serializes but the contract does not describe fails the test."""

from __future__ import annotations

import copy
import re
from functools import cache
from pathlib import Path
from typing import Any

import httpx
import jsonschema
import yaml

CONTRACT = Path(__file__).resolve().parents[4] / "contracts" / "openapi.yaml"
PREFIX = "/api/v1"


def _strict(node: Any) -> Any:
    if isinstance(node, dict):
        if "properties" in node and "additionalProperties" not in node:
            node["additionalProperties"] = False
        for value in node.values():
            _strict(value)
    elif isinstance(node, list):
        for value in node:
            _strict(value)
    return node


@cache
def _contract() -> dict[str, Any]:
    return yaml.safe_load(CONTRACT.read_text())


@cache
def _components() -> dict[str, Any]:
    return _strict(copy.deepcopy(_contract()["components"]))


@cache
def _templates() -> list[tuple[re.Pattern[str], str]]:
    paths = sorted(_contract()["paths"], key=lambda p: p.count("{"))  # literal routes win over templated ones
    return [(re.compile("^" + re.sub(r"\{[^}]+\}", "[^/]+", p) + "$"), p) for p in paths]


def check_contract(method: str, path: str, response: httpx.Response) -> None:
    template = next(t for pattern, t in _templates() if pattern.match(path))
    declared = _contract()["paths"][template][method]["responses"]
    status = str(response.status_code)
    assert status in declared, f"{method.upper()} {template}: status {status} is not in the contract: {response.text}"
    schema = declared[status].get("content", {}).get("application/json", {}).get("schema")
    if schema is None or response.status_code == 304:
        return
    jsonschema.Draft202012Validator({**schema, "components": _components()}).validate(response.json())


async def get(
    client: httpx.AsyncClient, path: str, status: int = 200, headers: dict | None = None, **params: Any
) -> Any:
    r = await client.get(PREFIX + path, params=params, headers=headers)
    assert r.status_code == status, f"GET {path}: {r.status_code} {r.text}"
    check_contract("get", PREFIX + path, r)
    return r.json()


async def send(
    client: httpx.AsyncClient, method: str, path: str, status: int = 200, headers: dict | None = None, **kw: Any
) -> Any:
    r = await client.request(method.upper(), PREFIX + path, headers=headers, **kw)
    assert r.status_code == status, f"{method.upper()} {path}: {r.status_code} {r.text}"
    check_contract(method, PREFIX + path, r)
    return r.json() if r.content else None
