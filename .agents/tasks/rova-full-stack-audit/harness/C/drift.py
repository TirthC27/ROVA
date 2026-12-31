"""Audit harness (Agent C): compare check constraints, column defaults and index names of a schema built by the
migrations with one built from the ORM metadata (alembic check does not compare check constraints)."""
import asyncio, json, os, subprocess, sys
sys.path.insert(0, os.getcwd())
import asyncpg
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
import app.models  # noqa: F401
from app.core.db import Base

URL = os.environ["ROVA_DATABASE_URL"]

async def snap():
    c = await asyncpg.connect(URL.replace("+asyncpg", ""))
    checks = {(r[0], r[1]): r[2] for r in await c.fetch("""select n.nspname||'.'||t.relname, c.conname, pg_get_constraintdef(c.oid)
        from pg_constraint c join pg_class t on t.oid=c.conrelid join pg_namespace n on n.oid=t.relnamespace
        where n.nspname in ('public','sensitive') and c.contype in ('c','u','f','p')""")}
    defaults = {(r[0], r[1]): (r[2], r[3]) for r in await c.fetch("""select table_schema||'.'||table_name, column_name, column_default, is_nullable
        from information_schema.columns where table_schema in ('public','sensitive')""")}
    idx = {(r[0], r[1]) for r in await c.fetch("select schemaname||'.'||tablename, indexname from pg_indexes where schemaname in ('public','sensitive')")}
    await c.close()
    return checks, defaults, idx

async def main():
    a = await snap()
    eng = create_async_engine(URL)
    async with eng.begin() as conn:
        for s in ("drop schema public cascade", "create schema public", "drop schema if exists sensitive cascade",
                  "create extension postgis", "create extension pg_trgm", "create schema sensitive"):
            await conn.execute(text(s))
        await conn.run_sync(Base.metadata.create_all)
    await eng.dispose()
    b = await snap()
    tables = {f"{t.schema or 'public'}.{t.name}" for t in Base.metadata.tables.values()}
    out = {"ormTables": len(tables)}
    for name, x, y in (("constraints", a[0], b[0]), ("columnDefaultsNullability", a[1], b[1])):
        keys = {k for k in set(x) | set(y) if k[0] in tables}
        out[name] = sorted([{"object": f"{k[0]}:{k[1]}", "migrations": str(x.get(k)), "orm": str(y.get(k))}
                            for k in keys if x.get(k) != y.get(k)], key=lambda d: d["object"])
    ai = {k for k in a[2] if k[0] in tables}; bi = {k for k in b[2] if k[0] in tables}
    out["indexesOnlyInMigrations"] = sorted(map(":".join, ai - bi)); out["indexesOnlyInOrm"] = sorted(map(":".join, bi - ai))
    json.dump(out, open(os.path.join(os.environ["AUDIT_TMP"], "C", "orm_drift.json"), "w"), indent=1)
    print(json.dumps(out, indent=1)[:5000])

asyncio.run(main())
