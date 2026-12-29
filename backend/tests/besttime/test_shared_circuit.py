"""Batch 2: the provider circuit is shared through the ledger, so one process's failures stop paid calls in every
process. Other processes are simulated by writing their completed ledger rows directly."""

from __future__ import annotations

from app.domains.crowds.besttime.models import BestTimeUsage
from tests.besttime.test_service import _demand, _dest, fake  # noqa: F401  (fixture)


async def _other_process_calls(session, outcomes: list[str]) -> None:  # noqa: ANN001
    for o in outcomes:
        session.add(
            BestTimeUsage(
                operation="live",
                bucket="forecast",
                trigger="destination_view",
                status="failed" if o.startswith("error_") else "completed",
                reserved_credits=1,
                charged_credits=0 if o.startswith("error_") else 1,
                outcome=o,
            )
        )
    await session.commit()


async def test_recent_failures_in_another_process_open_the_circuit(client, session, fake):  # noqa: ANN001, F811
    did = await _dest(session)
    await _other_process_calls(
        session, ["error_server", "error_timeout", "error_server", "error_network", "error_server"]
    )
    item = (await _demand(client, did))["items"][0]
    assert fake.calls == [] and item["status"] == "unavailable"


async def test_a_recent_success_keeps_the_circuit_closed(client, session, fake):  # noqa: ANN001, F811
    did = await _dest(session)
    await _other_process_calls(session, ["error_server"] * 4 + ["ok"])
    await _demand(client, did)
    assert fake.count("forecast_new") == 1


async def test_bad_requests_do_not_open_the_circuit(client, session, fake):  # noqa: ANN001, F811
    did = await _dest(session)
    await _other_process_calls(session, ["error_bad_request"] * 5)
    await _demand(client, did)
    assert fake.count("forecast_new") == 1
