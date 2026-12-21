"""Demo/live separation.

* The database is stamped with its mode on first start (`deployment_marker`). The API refuses to start if the
  configured ROVA_MODE differs, so a demo API cannot be pointed at the live database or the reverse.
* In live mode, startup also fails if any demo artefact exists (simulated data sources, demo identities,
  demo purchases or demo plan products). The same check is available as scripts/verify_no_demo_data.py.
* Demo-only endpoints exist in both modes (identical contract) but return 404 `demo_mode_disabled` in live.
"""

from __future__ import annotations

from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.models import DataSource, DeploymentMarker

DEMO_CHECKS = {
    "simulated_data_sources": "select count(*) from data_sources where is_simulated",
    "demo_identities": "select count(*) from auth_identities where provider = 'demo'",
    "demo_purchases": "select count(*) from purchases where provider = 'demo'",
    "demo_plan_products": "select count(*) from plan_provider_products where provider = 'demo'",
    "demo_crowd_basis": "select count(*) from crowd_conditions where basis = 'simulated'",
    "demo_location_disclosure": "select count(*) from user_consents where purpose = 'location' "
    "and upper(policy_version) like 'DEMO%'",
}


class ModeMismatch(RuntimeError):
    pass


async def demo_artefacts(session: AsyncSession) -> dict[str, int]:
    return {k: int(await session.scalar(text(q)) or 0) for k, q in DEMO_CHECKS.items()}


async def ensure_mode(session: AsyncSession) -> str:
    mode = get_settings().mode
    await session.execute(insert(DeploymentMarker).values(id=1, mode=mode).on_conflict_do_nothing())
    stamped = await session.scalar(select(DeploymentMarker.mode).where(DeploymentMarker.id == 1))
    if stamped != mode:
        raise ModeMismatch(f"Database is stamped '{stamped}' but ROVA_MODE={mode}. Use the matching database.")
    if mode == "live":
        found = {k: v for k, v in (await demo_artefacts(session)).items() if v}
        if found:
            raise ModeMismatch(f"Live database contains demo artefacts: {found}")
    await session.commit()
    return mode


def require_demo() -> None:
    if not get_settings().is_demo:
        raise ApiError(404, "demo_mode_disabled", "This endpoint is only available in the demo environment.")


async def simulated_source_count(session: AsyncSession) -> int:
    return int(await session.scalar(select(func.count()).where(DataSource.is_simulated)) or 0)
