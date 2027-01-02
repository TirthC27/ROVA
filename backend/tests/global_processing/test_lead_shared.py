import pytest

from app.domains.discovery.venues.global_processing import guard, pipeline, precedence, schema
from app.domains.discovery.venues.global_processing.assessment import Action, Assessment, Confidence, Dimension
from tests.global_processing.factory import make_record


def _a(action, confidence=Confidence.HIGH, rule="x.y"):
    return Assessment(
        destination_id=make_record().id, dimension=Dimension.ACCESS, value="v", rule_id=rule,
        evidence_source="s", confidence=confidence, action=action,
    )  # fmt: skip


@pytest.mark.parametrize(
    ("status", "actions", "expected"),
    [
        ("inactive", [Action.INVALIDATE], "PRESERVED_INACTIVE"),
        ("active", [Action.RESTRICT, Action.INVALIDATE], "INVALID"),
        ("active", [Action.RESOLVE_DUPLICATE, Action.RESTRICT], "RESTRICTED"),
        ("active", [Action.REVIEW, Action.RESOLVE_DUPLICATE], "DUPLICATE_CANDIDATE"),
        ("active", [Action.ENRICH, Action.REVIEW], "NEEDS_REVIEW"),
        ("active", [Action.ENRICH, Action.NONE], "ELIGIBLE"),
    ],
)
def test_precedence(status, actions, expected):
    assert precedence.outcome(status, [_a(x) for x in actions]) == expected


def test_restriction_without_high_confidence_is_only_review():
    assert precedence.outcome("active", [_a(Action.RESTRICT, Confidence.MEDIUM)]) == "NEEDS_REVIEW"


def test_failed_stage_keeps_the_record_with_every_dimension(monkeypatch):
    def boom(record):
        raise RuntimeError("contains a name")

    monkeypatch.setattr(pipeline.semantic, "assess", boom)
    rows = pipeline.process_chunk([make_record()], {}, {})
    (master,) = rows["master"]
    assert master["processing_status"] == "NEEDS_REVIEW"
    assert set(master) == set(schema.MASTER)
    assert all(master[f"dim_{d}"] for d in Dimension)
    assert "contains a name" not in master["assessments"]
    for name, dataset_rows in rows.items():
        for row in dataset_rows:
            assert set(row) == set(schema.DATASETS[name][1]), name


def test_guards():
    guard.require_disposable("postgresql+asyncpg://u@127.0.0.1:1/rova_disposable_x")
    for url in ("postgresql+asyncpg://u@db.example.com/rova_test", "postgresql+asyncpg://u@127.0.0.1/rova"):
        with pytest.raises(ValueError):
            guard.require_disposable(url)
    for name in ("public", "Bad", "x;drop", "pg_temp"):
        with pytest.raises(ValueError):
            guard.check_schema(name)
