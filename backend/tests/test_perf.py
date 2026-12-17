"""Performance benchmarks (run explicitly: `pytest -m perf -s`). Synthetic TEST rows only, in the test DB.

Results are written to var/perf-results.json and copied into docs/backend/TEST_REPORT.md by hand. They are
measurements of this environment, not production targets.
"""

from __future__ import annotations

import json
import random
import statistics
import time
from pathlib import Path

import pytest
from sqlalchemy import text

from tests import factories as f

pytestmark = pytest.mark.perf
N = 50_000


def pct(values: list[float], p: float) -> float:
    return round(statistics.quantiles(values, n=100)[int(p) - 1], 2)


async def test_benchmark_geospatial_queries(client, session):
    sid = await f.source(session)
    await session.execute(
        text("""
        insert into destinations (id, name, category, location, country_code, source_id, source_ref)
        select gen_random_uuid(), 'TEST perf ' || g,
               (array['beach','viewpoint','fort','lake','waterfall','park'])[1 + g % 6],
               geography(ST_SetSRID(ST_MakePoint(68 + random() * 29, 8 + random() * 27), 4326)),
               'IN', :sid, 'perf:' || g
        from generate_series(1, :n) g"""),
        {"sid": sid, "n": N},
    )
    await session.execute(
        text("""
        insert into crowd_conditions (destination_id, status, level, basis, confidence, as_of, valid_until)
        select id, 'estimated', (array['low','moderate','high'])[1 + (random()*2)::int], 'rova_contributor_sample',
               'low', now(), now() + interval '1 hour' from destinations where random() < 0.3""")
    )
    await session.commit()
    await session.execute(text("analyze destinations"))
    await session.execute(text("analyze crowd_conditions"))
    await session.commit()
    rng = random.Random(1)
    points = [(8 + rng.random() * 27, 68 + rng.random() * 29) for _ in range(120)]

    async def measure(path: str, params_fn) -> dict:  # noqa: ANN001
        lat = []
        for la, lo in points[:20]:  # warm-up
            await client.get(path, params=params_fn(la, lo))
        for la, lo in points:
            t = time.perf_counter()
            r = await client.get(path, params=params_fn(la, lo))
            lat.append((time.perf_counter() - t) * 1000)
            assert r.status_code == 200, r.text
        return {"n": len(lat), "p50_ms": pct(lat, 50), "p95_ms": pct(lat, 95), "max_ms": round(max(lat), 2)}

    plan = (
        await session.execute(
            text(
                "explain (analyze, format json) select id from destinations where status='active' and "
                "ST_DWithin(location, geography(ST_SetSRID(ST_MakePoint(74, 15), 4326)), 25000) "
                "order by ST_Distance(location, geography(ST_SetSRID(ST_MakePoint(74, 15), 4326))) limit 20"
            )
        )
    ).scalar()
    plan_text = json.dumps(plan)
    results = {
        "rows": N,
        "uses_gist_index": "idx_destinations_location" in plan_text,
        "sql_radius_25km_exec_ms": plan[0]["Execution Time"],
        "GET /destinations r=25km": await measure(
            "/api/v1/destinations", lambda la, lo: {"lat": la, "lon": lo, "radius_m": 25000}
        ),
        "GET /quiet-nearby r=15km": await measure("/api/v1/quiet-nearby", lambda la, lo: {"lat": la, "lon": lo}),
        "GET /crowds/conditions bbox 0.5deg": await measure(
            "/api/v1/crowds/conditions", lambda la, lo: {"bbox": f"{lo},{la},{lo + 0.5},{la + 0.5}"}
        ),
    }
    out = Path(__file__).resolve().parents[1] / "var" / "perf-results.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(results, indent=2))
    print(json.dumps(results, indent=2))
    assert results["uses_gist_index"]
