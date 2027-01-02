"""Investigation D: upgrade path main(0013) -> #14(0016) -> #15(0017) on a database holding synthetic rows, plus
re-run, interrupted-migration, downgrade and index-use checks. Synthetic fixtures only; runs inside drun.sh."""
import asyncio, json, os, subprocess, sys, uuid
import asyncpg

URL = os.environ["PGURL"]
WTB = "/projects/sandbox/ROVA/.worktrees/diffaudit-d-{}/backend"
RES = []


def rec(name, **kw):
    RES.append({"check": name, **kw})
    print(json.dumps(RES[-1], default=str), flush=True)


def alembic(ref, *a):
    r = subprocess.run(["alembic", *a], cwd=WTB.format(ref), capture_output=True, text=True)
    err = "" if r.returncode == 0 else [l for l in r.stderr.strip().splitlines() if l.strip()][-1][:300]
    return r.returncode, err


async def q(sql, *a):
    c = await asyncpg.connect(URL)
    try:
        return [tuple(x) for x in await c.fetch(sql, *a)]
    finally:
        await c.close()


async def v(sql, *a):
    r = await q(sql, *a)
    return r[0][0] if r else None


async def ex(sql, *a):
    c = await asyncpg.connect(URL)
    try:
        await c.execute(sql, *a)
        return "ok"
    except Exception as e:  # noqa: BLE001
        return f"error {getattr(e, 'sqlstate', '')}: {str(e).splitlines()[0][:200]}"
    finally:
        await c.close()


def week(days):
    return json.dumps({"days": days})


def day(hours, open_24h=False):
    return {"hours": hours, "open_24h": open_24h}


H24 = [10 * (i % 10) for i in range(24)]
WEEKS = {
    "bt-full": week([day(H24) for _ in range(7)]),
    "bt-closed-hours": week([day([None] * 6 + H24[6:]) for _ in range(7)]),
    "bt-open24-nullhour": week([day([None] + H24[1:], True) for _ in range(7)]),
    "bt-six-days": week([day(H24) for _ in range(6)]),
    "bt-all-null-day": week([day([None] * 24)] + [day(H24) for _ in range(6)]),
    "bt-half-values": week([day([0.5, 1.5, 2.5, 3.5] + [4] * 20) for _ in range(7)]),
    "bt-clamp": week([day([-5, 40000] + [1] * 22) for _ in range(7)]),
    "bt-null-week": None,
}


async def main():
    sys.path.insert(0, WTB.format("pr15"))
    rc = alembic("main", "upgrade", "head")
    rec("main_upgrade_head", rc=rc, rev=await v("select version_num from alembic_version"))
    # synthetic fixtures
    src, d1, d2, u1, u2 = (uuid.uuid4() for _ in range(5))
    await ex("insert into data_sources(id,key,name,kind,license_name,attribution_text) values ($1,'audit-d','AUDIT D synthetic','destinations','TEST-ONLY','audit')", src)
    for d, n, lon, lat in ((d1, "AUDIT Synthetic Beach", 73.9, 15.1), (d2, "AUDIT Synthetic Fort", 73.95, 15.2)):
        await ex("insert into destinations(id,name,category,location,country_code,timezone,source_id,source_ref) values ($1,$2,'beach',ST_GeogFromText($3),'IN','Asia/Kolkata',$4,$5)",
                 d, n, f"SRID=4326;POINT({lon} {lat})", src, str(d))
    for u in (u1, u2):
        await ex("insert into users(id, display_name) values ($1,'AUDIT D user')", u)
    await ex("insert into user_consents(user_id,purpose,granted,policy_version) values ($1,'location',true,'v1'),($2,'location',false,'v1'),($1,'community_sharing',true,'v1')", u1, u2)
    for vid, w in WEEKS.items():
        r = await ex("insert into besttime_venues(venue_id,name,forecast_status,week) values ($1,'AUDIT venue','ok',$2::jsonb)", vid, w)
        if r != "ok":
            rec("fixture_error", venue=vid, result=r)
    rec("fixtures", destinations=await v("select count(*) from destinations"), consents=await v("select count(*) from user_consents"),
        besttime_venues=await v("select count(*) from besttime_venues"))

    # main -> #14 head
    rc = alembic("pr14", "upgrade", "head")
    rec("pr14_upgrade_from_0013_with_rows", rc=rc, rev=await v("select version_num from alembic_version"))
    rec("0014_generation_backfill", rows=await q("select purpose, granted, generation from user_consents order by user_id=$1 desc, purpose", u1))
    rec("0015_trigger_counters", exists=await v("select to_regclass('trigger_counters') is not null"),
        pk=await v("select pg_get_constraintdef(oid) from pg_constraint where conrelid='trigger_counters'::regclass and contype='p'"))
    # compare SQL-derived week_hours with Python twin (from #15 code; #14 has the same function body)
    from app.domains.crowds.besttime.read import week_hours_from_json  # noqa: E402
    rows = await q("select venue_id, week::text, week_hours from besttime_venues order by venue_id")
    mism = []
    for vid, w, wh in rows:
        py = week_hours_from_json(json.loads(w) if w else None)
        sqlv = list(wh) if wh is not None else None
        if py != sqlv:
            idx = [i for i in range(168) if (py or [None]*168)[i] != (sqlv or [None]*168)[i]][:6]
            mism.append({"venue": vid, "first_diff_cells": idx, "sql": [sqlv[i] for i in idx] if sqlv else None,
                         "python": [py[i] for i in idx] if py else None})
    rec("0016_backfill_vs_python_twin", venues=len(rows), filled=sum(1 for r in rows if r[2] is not None), mismatches=mism,
        summary={r[0]: (None if r[2] is None else (len(r[2]), r[2][:3])) for r in rows})
    await ex("update besttime_venues set week=$1::jsonb where venue_id='bt-null-week'", WEEKS["bt-full"])
    await ex("insert into besttime_venues(venue_id,name,forecast_status,week) values ('bt-insert-after','AUDIT','ok',$1::jsonb)", WEEKS["bt-full"])
    await ex("update besttime_venues set week_hours='{1,2,3}' where venue_id='bt-full'")
    rec("0016_trigger_on_insert_update", null_week_updated=await v("select array_length(week_hours,1) from besttime_venues where venue_id='bt-null-week'"),
        inserted=await v("select array_length(week_hours,1) from besttime_venues where venue_id='bt-insert-after'"),
        direct_write_overridden=await v("select array_length(week_hours,1) from besttime_venues where venue_id='bt-full'"))

    # #14-applied 0016 then #15 code: the edited 0016 is not re-run
    rc = alembic("pr15", "upgrade", "head")
    rec("pr15_upgrade_from_pr14_0016_with_rows", rc=rc, rev=await v("select version_num from alembic_version"))
    rec("0017_index", valid=await q("select c.relname, i.indisvalid, pg_get_indexdef(i.indexrelid) from pg_index i join pg_class c on c.oid=i.indexrelid where c.relname='ix_destinations_name_trgm_gist'"))
    rc = alembic("pr15", "check")
    rec("pr15_alembic_check_after_stack_upgrade", rc=rc)
    # index use for the KNN query (2 rows: force the planner off seq scans)
    c = await asyncpg.connect(URL)
    await c.execute("set enable_seqscan=off")
    plan = await c.fetch("explain select id from destinations order by (lower(name::text) || ' ') <-> 'synth' limit 5")
    await c.close()
    rec("0017_knn_plan_uses_gist", plan=[r[0] for r in plan][:4])
    rec("data_preserved_after_stack", destinations=await v("select count(*) from destinations"), consents=await v("select count(*) from user_consents"),
        besttime=await v("select count(*) from besttime_venues"))

    # re-run / interrupted 0016: stamp back to 0015 without undoing 0016 objects, then upgrade with each version of 0016
    alembic("pr15", "downgrade", "0016")
    for ref in ("pr14", "pr15"):
        alembic(ref, "stamp", "0015")
        rc = alembic(ref, "upgrade", "0016")
        rec(f"0016_rerun_after_interrupt_{ref}_code", rc=rc, rev=await v("select version_num from alembic_version"),
            week_hours_filled=await v("select count(*) from besttime_venues where week_hours is not null"))
        if rc[0] != 0:
            await ex("update alembic_version set version_num='0016'")
    # interrupted 0017: build the index, mark it invalid, re-run the upgrade
    await ex("create index ix_destinations_name_trgm_gist on destinations using gist ((lower(name::text) || ' ') gist_trgm_ops (siglen=32))")
    await ex("update pg_index set indisvalid=false where indexrelid='ix_destinations_name_trgm_gist'::regclass")
    rc = alembic("pr15", "upgrade", "head")
    rec("0017_rerun_after_invalid_index", rc=rc, valid=await v("select i.indisvalid from pg_index i join pg_class c on c.oid=i.indexrelid where c.relname='ix_destinations_name_trgm_gist'"))

    # downgrade with data
    rc = alembic("pr15", "downgrade", "0013")
    rec("pr15_downgrade_to_0013_with_rows", rc=rc, rev=await v("select version_num from alembic_version"),
        week_hours_col=await v("select count(*) from information_schema.columns where table_name='besttime_venues' and column_name='week_hours'"),
        generation_col=await v("select count(*) from information_schema.columns where table_name='user_consents' and column_name='generation'"),
        trigger_counters=await v("select to_regclass('trigger_counters') is not null"),
        functions_left=await v("select count(*) from pg_proc where proname like 'besttime\\_%'"),
        gist_index=await v("select to_regclass('ix_destinations_name_trgm_gist') is not null"),
        rows=(await v("select count(*) from destinations"), await v("select count(*) from user_consents"), await v("select count(*) from besttime_venues")))
    rc = alembic("main", "check")
    rec("main_alembic_check_after_stack_downgrade", rc=rc)
    rc = alembic("pr15", "upgrade", "head")
    rec("pr15_reupgrade_after_downgrade", rc=rc, rev=await v("select version_num from alembic_version"),
        generation=await q("select granted, generation from user_consents where purpose='location' order by granted"))
    rc = alembic("pr15", "downgrade", "base")
    rec("pr15_downgrade_base_with_rows", rc=rc, rev=await v("select version_num from alembic_version"))
    json.dump(RES, open(os.path.join(os.environ["DSCR"], "out", "upgrade_path.json"), "w"), indent=1, default=str)


asyncio.run(main())
