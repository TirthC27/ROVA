"""Audit harness (Agent C): dump the schema PostgreSQL actually holds after migrations, as JSON on stdout."""
import asyncio, json, os
import asyncpg

SCHEMAS = ("public", "sensitive", "venue_staging")

async def main():
    c = await asyncpg.connect(os.environ["ROVA_DATABASE_URL"].replace("+asyncpg", ""))
    async def q(sql, *a):
        return [dict(r) for r in await c.fetch(sql, *a)]
    ext = await q("select extname, extversion from pg_extension order by 1")
    schemas = [r["nspname"] for r in await q("select nspname from pg_namespace where nspname = any($1) order by 1", list(SCHEMAS))]
    tables = await q("""select n.nspname as schema, c.relname as name, c.relpersistence::text as persistence
        from pg_class c join pg_namespace n on n.oid=c.relnamespace
        where c.relkind='r' and n.nspname = any($1) and c.relname <> 'spatial_ref_sys' order by 1,2""", list(SCHEMAS))
    for t in tables:
        fq = f'{t["schema"]}.{t["name"]}'
        t["columns"] = await q("""select a.attname as name, format_type(a.atttypid,a.atttypmod) as type,
            not a.attnotnull as nullable, pg_get_expr(d.adbin,d.adrelid) as "default", a.attidentity::text as identity
            from pg_attribute a left join pg_attrdef d on d.adrelid=a.attrelid and d.adnum=a.attnum
            where a.attrelid=$1::regclass and a.attnum>0 and not a.attisdropped order by a.attnum""", fq)
        t["constraints"] = await q("""select conname as name, contype::text as type, pg_get_constraintdef(oid) as definition
            from pg_constraint where conrelid=$1::regclass order by contype, conname""", fq)
        t["indexes"] = await q("""select i.relname as name, am.amname as method, ix.indisunique as "unique",
            pg_get_indexdef(ix.indexrelid) as definition from pg_index ix join pg_class i on i.oid=ix.indexrelid
            join pg_am am on am.oid=i.relam where ix.indrelid=$1::regclass order by 1""", fq)
        t["triggers"] = await q("""select tgname as name, pg_get_triggerdef(oid) as definition from pg_trigger
            where tgrelid=$1::regclass and not tgisinternal order by 1""", fq)
    fks_unindexed = await q("""
        select n.nspname||'.'||t.relname as table, c.conname as name, pg_get_constraintdef(c.oid) as definition
        from pg_constraint c join pg_class t on t.oid=c.conrelid join pg_namespace n on n.oid=t.relnamespace
        where c.contype='f' and n.nspname = any($1)
          and not exists (select 1 from pg_index i where i.indrelid=c.conrelid and i.indpred is null
                          and (i.indkey::int2[])[0:array_length(c.conkey,1)-1] @> c.conkey)
        order by 1,2""", list(SCHEMAS))
    spatial = await q("""select f_table_schema as schema, f_table_name as table, f_geography_column as column, type, srid, 'geography' as kind
        from geography_columns union all select f_table_schema, f_table_name, f_geometry_column, type, srid, 'geometry'
        from geometry_columns order by 1,2,3""")
    funcs = await q("""select p.proname as name from pg_proc p join pg_namespace n on n.oid=p.pronamespace
        where n.nspname='public' and p.proname like 'rova\\_%' order by 1""")
    ver = (await c.fetchval("show server_version")), (await c.fetchval("select postgis_lib_version()"))
    rev = await c.fetchval("select to_regclass('alembic_version') is not null")
    rev = await c.fetchval("select version_num from alembic_version") if rev else None
    ref = {}
    for t in ("destination_categories","local_awareness_categories","plans","creator_programme","reward_catalogue",
              "data_sources","destinations","places","users","timezone_areas"):
        if await c.fetchval("select to_regclass($1) is not null", t):
            ref[t] = await c.fetchval(f"select count(*) from {t}")
    print(json.dumps({"postgres": ver[0], "postgis": ver[1], "alembicRevision": rev, "extensions": ext,
        "schemas": schemas, "tables": tables, "foreignKeysWithoutLeadingIndex": fks_unindexed,
        "spatialColumns": spatial, "functions": funcs, "rowCountsAfterMigration": ref}, indent=1, default=str))
    await c.close()

asyncio.run(main())
