"""Audit harness (Agent C): capture the plans PostgreSQL chooses for the app's real geospatial and search queries
(auto_explain), on demo seed data plus synthetic filler rows. Plans and row counts only; timings are sandbox
figures and are not performance claims."""
import asyncio, json, os, re, sys, uuid

os.environ.update({"ROVA_ENVIRONMENT": "test", "ROVA_LOG_LEVEL": "CRITICAL", "ROVA_JWT_SIGNING_KEY": "audit-signing-key-" + "x" * 40,
    "ROVA_DOWNLOAD_SIGNING_KEY": "audit-download-key-" + "z" * 30, "ROVA_LOCAL_STORAGE_DIR": "/tmp/rova-audit/c/storage"})
sys.path.insert(0, os.getcwd())
import asyncpg, httpx
from app.core.db import dispose_engine
from app.main import create_app

URL = os.environ["ROVA_DATABASE_URL"].replace("+asyncpg", "")
LOG = "/tmp/rova-audit/c/pgrun/pg.log"
OUT = os.path.join(os.environ["AUDIT_TMP"], "C")

async def main():
    c = await asyncpg.connect(URL)
    await c.execute("""insert into destinations(id,name,category,location,country_code,source_id,source_ref)
        select gen_random_uuid(), 'AUDIT filler '||md5(g::text), 'park',
               ST_SetSRID(ST_MakePoint(73.0 + random()*3, 14.0 + random()*3),4326)::geography, 'IN',
               (select id from data_sources limit 1), 'filler-'||g from generate_series(1,30000) g""")
    await c.execute("analyze")
    counts = {t: await c.fetchval(f"select count(*) from {t}") for t in ("destinations", "footprints", "local_awareness_reports", "places")}
    for s in ("session_preload_libraries='auto_explain'", "auto_explain.log_min_duration=0", "auto_explain.log_analyze=on",
              "auto_explain.log_buffers=off", "auto_explain.log_timing=off"):
        await c.execute(f"alter database rova_audit_c set {s}")
    start = os.path.getsize(LOG)
    calls = [
        ("explore", "/api/v1/explore", {"lat": 15.01, "lon": 74.02}),
        ("destinations_radius", "/api/v1/destinations", {"lat": 15.01, "lon": 74.02, "radius_m": 10000}),
        ("destinations_bbox", "/api/v1/destinations", {"bbox": "74.0,15.0,74.2,15.2"}),
        ("search", "/api/v1/search", {"q": "Palolem"}),
        ("geofence_cell", "/api/v1/geofences", {"cell": "g1:1050:2540"}),
        ("community", "/api/v1/footprints/community", {"lat": 15.01, "lon": 74.02}),
        ("local_awareness", "/api/v1/local-awareness", {"lat": 15.01, "lon": 74.02}),
        ("quiet_nearby", "/api/v1/quiet-nearby", {"lat": 15.01, "lon": 74.02}),
    ]
    app = create_app()
    results = []
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app, raise_app_exceptions=False), base_url="http://test") as cl:
        for name, path, params in calls:
            pos = os.path.getsize(LOG)
            r = await cl.get(path, params=params)
            await asyncio.sleep(0.3)
            with open(LOG) as f:
                f.seek(pos)
                chunk = f.read()
            plans = chunk.split("LOG:  duration:")[1:]
            geo = [p for p in plans if re.search(r"ST_DWithin|ST_Intersects|ST_Distance|st_dwithin|st_intersects|similarity|st_distance", p)]
            scans = sorted({m.strip() for p in geo for m in re.findall(r"((?:Seq Scan|Index Scan|Bitmap Index Scan|Index Only Scan|Parallel Seq Scan)(?: using \S+)? on \S+)", p)})
            results.append({"call": name, "path": path, "status": r.status_code, "statements": len(plans),
                            "geoOrSearchStatements": len(geo), "scanNodesInThoseStatements": scans})
            with open(os.path.join(OUT, f"plan_{name}.txt"), "w") as f:
                f.write("\n-----\n".join(p[:3500] for p in geo[:6]))
            print(json.dumps(results[-1]))
    for s in ("session_preload_libraries", "auto_explain.log_min_duration", "auto_explain.log_analyze", "auto_explain.log_buffers", "auto_explain.log_timing"):
        await c.execute(f"alter database rova_audit_c reset {s}")
    # legacy observation geofence match: radius taken from a column of the indexed table
    plan = await c.fetch("""explain select id from destinations where status='active'
        and ST_DWithin(location, ST_SetSRID(ST_MakePoint(74.02,15.01),4326)::geography, geofence_radius_m)
        order by ST_Distance(location, ST_SetSRID(ST_MakePoint(74.02,15.01),4326)::geography) limit 1""")
    p = "\n".join(r[0] for r in plan)
    print("observation_match_plan:\n" + p)
    json.dump({"rowCounts": counts, "calls": results, "observationMatchPlan": p}, open(os.path.join(OUT, "explain.json"), "w"), indent=1)
    await c.close()
    await dispose_engine()

asyncio.run(main())
