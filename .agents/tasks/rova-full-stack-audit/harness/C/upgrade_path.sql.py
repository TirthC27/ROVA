"""Audit harness (Agent C): upgrade a database that holds synthetic rows from older revisions to head."""
import asyncio, os, subprocess, uuid
import asyncpg

URL = os.environ["ROVA_DATABASE_URL"].replace("+asyncpg", "")

def alembic(*a):
    r = subprocess.run(["alembic", *a], capture_output=True, text=True)
    print("alembic", *a, "rc=", r.returncode)
    if r.returncode:
        print(r.stderr[-3000:])
    return r.returncode

async def run(*stmts):
    c = await asyncpg.connect(URL)
    out = []
    for s in stmts:
        out.append(await c.fetch(s))
    await c.close()
    return out

async def one(sql):
    c = await asyncpg.connect(URL)
    v = await c.fetchval(sql)
    await c.close()
    return v

U = str(uuid.uuid4()); SRC = str(uuid.uuid4()); D = str(uuid.uuid4()); PL = str(uuid.uuid4()); BS = str(uuid.uuid4())

async def main():
    alembic("downgrade", "base")
    assert alembic("upgrade", "0003") == 0
    await run(f"insert into users(id, display_name) values ('{U}','Synthetic U')",
              f"insert into user_consents(user_id,purpose,granted,policy_version) values ('{U}','location_contribution',true,'old')")
    assert alembic("upgrade", "0007") == 0
    print("0004: old location_contribution rows after upgrade =",
          await one("select count(*) from user_consents where purpose='location_contribution'"))
    await run(f"""insert into data_sources(id,key,name,kind,license_name,attribution_text) values
                 ('{SRC}','osm-destinations','synthetic','destinations','ODbL 1.0','synthetic'),
                 ('{BS}','osm-boundaries','synthetic b','boundaries','ODbL 1.0','synthetic')""",
              f"""insert into destinations(id,name,category,location,country_code,source_id,source_ref) values
                 ('{D}','Synthetic Beach','beach',ST_GeogFromText('SRID=4326;POINT(73.9 15.1)'),'IN','{SRC}','node/123')""",
              f"""insert into places(id,kind,name,country_code,location,source_id,source_ref) values
                 ('{PL}','country','Synthetic country stand-in','IN',ST_GeogFromText('SRID=4326;POINT(78 20)'),'{BS}','relation/-42')""",
              f"""insert into footprints(id,user_id,destination_id,visited_at,location_verified)
                  values (gen_random_uuid(),'{U}','{D}',now(),true)""")
    assert alembic("upgrade", "head") == 0
    print("0008: destination_osm_refs backfilled =", await one(f"select count(*) from destination_osm_refs where destination_id='{D}' and osm_type='node' and osm_id=123"))
    print("0010: synthetic country places left =", await one("select count(*) from places where source_ref like 'relation/-%'"))
    print("data preserved: footprints =", await one("select count(*) from footprints"), "destinations =", await one("select count(*) from destinations"))
    print("new column defaults:", dict((await run("select boundary_type, crowd_contribution_eligible from destinations"))[0][0]))
    alembic("check")
    print("downgrade base with one destination present:")
    alembic("downgrade", "base")

asyncio.run(main())
