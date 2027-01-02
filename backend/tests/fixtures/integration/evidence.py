"""Records what each paid-provider safety check observed. With ROVA_PROVIDER_SAFETY_REPORT set to a file path, the
results are written there as JSON when the module finishes; nothing is written otherwise.

`mock_calls` counts the calls the test doubles received. `real_calls` counts requests for BestTime that reached a
network transport; `blocked_attempts` counts the ones the network guard refused (non-zero only in the control check
that proves the guard works)."""

from __future__ import annotations

import json
import os
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from tests.fixtures.integration.netguard import Guard


class Evidence:
    def __init__(self) -> None:
        self.checks: dict[str, dict[str, Any]] = {}

    @contextmanager
    def check(self, name: str, guard: Guard, *fakes: Any) -> Iterator[dict[str, Any]]:
        """One named check. It passes only if its body finishes. `fakes` are read when it ends; a body may also add
        counts to `entry["mock_calls"]` for doubles it creates itself."""
        entry: dict[str, Any] = {"check": name, "status": "fail", "mock_calls": {}}
        try:
            yield entry
            assert not guard.escaped
            entry["status"] = "pass"
        except pytest.skip.Exception as exc:
            entry["status"], entry["reason"] = "blocked", str(exc)
            raise
        finally:
            counted = Counter(entry["mock_calls"])
            for fake in fakes:
                counted.update(op for op, _ in fake.calls)
            entry["mock_calls"] = dict(sorted(counted.items()))
            entry["mock_call_total"] = sum(counted.values())
            entry["real_calls"] = len(guard.escaped)
            entry["blocked_attempts"] = len(guard.besttime_attempts)
            self.checks[name] = entry

    def write(self) -> None:
        target = os.environ.get("ROVA_PROVIDER_SAFETY_REPORT")
        if not target or not self.checks:
            return
        checks = list(self.checks.values())
        report = {
            "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "provider": "BestTime (mocked; synthetic destinations)",
            "real_call_count": sum(c["real_calls"] for c in checks),
            "mock_call_total": sum(c["mock_call_total"] for c in checks),
            "summary": {s: sum(c["status"] == s for c in checks) for s in ("pass", "fail", "blocked")},
            "checks": checks,
        }
        path = Path(target)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(report, indent=1) + "\n")


@pytest.fixture(scope="module")
def evidence() -> Iterator[Evidence]:
    record = Evidence()
    yield record
    record.write()
