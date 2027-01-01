"""Lane B (spec 14-18, 23-26): names, taxonomy, suitability, access, hours, content, crowd readiness.

Pure functions of an InputRecord: no database, no network. Both functions must be deterministic.
Assessments to return: NAME, CATEGORY, TOURISM, VISITOR, ACCESS, OPERATIONAL from `assess`;
CONTENT and CROWD from `finalize`.
"""

from __future__ import annotations

from app.domains.discovery.venues.global_processing.records import InputRecord
from app.domains.discovery.venues.global_processing.results import SemanticResult, SpatialResult


def assess(record: InputRecord) -> SemanticResult:
    raise NotImplementedError


def finalize(record: InputRecord, result: SemanticResult, spatial: SpatialResult) -> SemanticResult:
    """Content and crowd readiness, which depend on duplicate risk and geographic quality."""
    raise NotImplementedError
