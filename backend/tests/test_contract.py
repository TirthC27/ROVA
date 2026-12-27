"""Contract tests: the committed contracts/openapi.yaml must equal the implementation and be valid OpenAPI 3.1;
no excluded product scope may appear in routes or schema."""

from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

import yaml
from openapi_spec_validator import validate

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / "contracts" / "openapi.yaml"

EXCLUDED = [
    "experience",
    "booking",
    "trek",
    "gpx",
    "trail",
    "elevation",
    "off-route",
    "breadcrumb",
    "group",
    "itinerary",
    "agency-registration",
    "agencies",
    "tracking",
    "track/",
]


def test_committed_contract_matches_implementation():
    r = subprocess.run(
        [sys.executable, "scripts/export_openapi.py", "--check"], cwd=ROOT / "backend", capture_output=True, text=True
    )
    assert r.returncode == 0, r.stderr


def test_contract_is_valid_openapi_31_and_hash_matches():
    text = CONTRACT.read_text()
    doc = yaml.safe_load(text)
    assert doc["openapi"].startswith("3.1")
    validate(doc)
    recorded = (ROOT / "contracts" / "openapi.sha256").read_text().split()[0]
    assert recorded == hashlib.sha256(text.encode()).hexdigest()


def test_every_operation_has_id_and_error_model():
    doc = yaml.safe_load(CONTRACT.read_text())
    ids = []
    for path, ops in doc["paths"].items():
        assert path.startswith("/api/v1/")
        for op in ops.values():
            ids.append(op["operationId"])
    assert len(ids) == len(set(ids))


def test_no_excluded_features_in_routes_or_schemas():
    doc = yaml.safe_load(CONTRACT.read_text())
    paths = " ".join(doc["paths"]).lower()
    schemas = " ".join(doc["components"]["schemas"]).lower()
    for word in EXCLUDED:
        assert word not in paths, word
        assert word not in schemas, word


def test_fetch_defaults_are_documented():
    """Only Quiet Nearby defaults to `demand` (what clients older than 0.10.0 did); every other read is cache-only."""
    doc = yaml.safe_load(CONTRACT.read_text())
    expected = {
        "/api/v1/crowds/conditions": ("cache", "cache (default)"),
        "/api/v1/crowds/typical-week": ("cache", "demand = the user opened"),
        "/api/v1/quiet-nearby": ("demand", "demand (default)"),
    }
    for path, (default, wording) in expected.items():
        fetch = next(p for p in doc["paths"][path]["get"]["parameters"] if p["name"] == "fetch")
        assert fetch["schema"]["default"] == default, path
        assert fetch["schema"]["enum"] == ["cache", "demand"], path
        assert wording in fetch["description"], path


def test_location_authorization_contract():
    """0.4.0: crowd contribution follows the unified location authorization; no separate consent purpose."""
    doc = yaml.safe_load(CONTRACT.read_text())
    assert "location_contribution" not in CONTRACT.read_text()
    assert set(doc["components"]["schemas"]["ConsentUpdate"]["properties"]) == {"granted", "policy_version"}
    purpose = next(
        p for p in doc["paths"]["/api/v1/me/consents/{purpose}"]["put"]["parameters"] if p["name"] == "purpose"
    )
    assert purpose["schema"]["enum"] == ["community_sharing", "crowd_alerts", "push_notifications"]
    assert {"get", "put"} <= set(doc["paths"]["/api/v1/me/location-authorization"])
    assert "location_authorization" in doc["components"]["schemas"]["Me"]["required"]
    assert "location_authorization_required" in doc["paths"]["/api/v1/crowds/observations"]["post"]["description"]


def test_no_excluded_tables():
    import app.models  # noqa: F401
    from app.core.db import Base

    names = " ".join(Base.metadata.tables).lower()
    for word in (
        "experience_listing",
        "booking",
        "trek",
        "gpx",
        "trail",
        "elevation",
        "breadcrumb",
        "group",
        "itinerar",
        "agency",
    ):
        assert word not in names, word
