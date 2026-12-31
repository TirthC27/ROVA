"""Audit harness (Agent C): behaviour probes against the migrated disposable database, through the real app
(ASGI transport, no sockets to providers). Synthetic rows only. Prints one JSON object per probe."""
import asyncio, io, json, os, sys, uuid
from datetime import UTC, datetime, timedelta

os.environ.update({
    "ROVA_ENVIRONMENT": "test", "ROVA_JWT_SIGNING_KEY": "audit-signing-key-" + "x" * 40,
    "ROVA_CONTRIBUTOR_HASH_SECRET": "audit-contributor-secret-" + "y" * 20,
    "ROVA_DOWNLOAD_SIGNING_KEY": "audit-download-key-" + "z" * 30,
    "ROVA_LOCAL_STORAGE_DIR": "/tmp/rova-audit/c/storage", "ROVA_API_BASE_URL": "http://test",
    "ROVA_LOG_LEVEL": "CRITICAL", "ROVA_LOCATION_DISCLOSURE_VERSION": "audit-location-v1",
})
sys.path.insert(0, os.getcwd())
import httpx
from PIL import Image
from sqlalchemy import text

from app.core.db import get_sessionmaker, dispose_engine
from app.core.storage import local_path
from app.domains.auth.service import create_session
from app.domains.discovery.ingestion import ingest_bbox
from app.main import create_app

RESULTS = []

def rec(name, **kw):
    RESULTS.append({"probe": name, **kw})
    print(json.dumps(RESULTS[-1], default=str), flush=True)

async def sql(q, **p):
    async with get_sessionmaker()() as s:
        r = await s.execute(text(q), p)
        rows = [tuple(x) for x in r.fetchall()] if r.returns_rows else r.rowcount
        await s.commit()
        return rows

async def scalar(q, **p):
    r = await sql(q, **p)
    return r[0][0] if r else None

async def err(q, **p):
    try:
        await sql(q, **p)
        return "accepted"
    except Exception as e:  # noqa: BLE001
        o = getattr(e, "orig", e)
        return f"rejected {getattr(o, 'sqlstate', '')}: {str(o).splitlines()[0][:220]}"

async def user(name, roles=()):
    uid = uuid.uuid4()
    await sql("insert into users(id, display_name, onboarding_completed_at) values (:u, :n, now())", u=uid, n=name)
    await sql("insert into auth_identities(id,user_id,provider,subject,email) values (gen_random_uuid(),:u,'google',:s,:e)",
              u=uid, s=f"audit-{uid}", e=f"{uid.hex[:8]}@audit.invalid")
    for r in roles:
        await sql("insert into user_roles(user_id, role) values (:u, :r)", u=uid, r=r)
    async with get_sessionmaker()() as s:
        t = await create_session(s, uid, "audit")
        await s.commit()
    return uid, {"Authorization": f"Bearer {t.access_token}"}

SRC = uuid.uuid4()

async def dest(name, lat, lon, category="beach", source=None, ref=None):
    d = uuid.uuid4()
    await sql("""insert into destinations(id,name,category,location,country_code,timezone,source_id,source_ref)
        values (:i,:n,:c,ST_GeogFromText(:w),'IN','Asia/Kolkata',:s,:r)""",
        i=d, n=name, c=category, w=f"SRID=4326;POINT({lon} {lat})", s=source or SRC, r=ref or str(d))
    return d

def jpeg():
    b = io.BytesIO()
    Image.new("RGB", (200, 150), (10, 120, 90)).save(b, "JPEG")
    return b.getvalue()

async def upload(c, h, purpose):
    r = await c.post("/api/v1/media", headers=h, data={"purpose": purpose}, files={"file": ("a.jpg", jpeg(), "image/jpeg")})
    assert r.status_code == 201, r.text
    mid = r.json()["id"]
    await sql("update media_uploads set status='approved' where id=:i", i=uuid.UUID(mid))  # moderation approval
    return mid

def fp_body(d, lat, lon, **kw):
    return {"destination_id": str(d), "current_lat": lat, "current_lon": lon, "accuracy_m": 10,
            "observed_at": datetime.now(UTC).isoformat(), **kw}

async def main():
    await sql("""insert into data_sources(id,key,name,kind,license_name,attribution_text)
        values (:i,'audit-fixture','AUDIT synthetic','destinations','TEST-ONLY','audit')""", i=SRC)
    app = create_app()
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app, raise_app_exceptions=False), base_url="http://test") as c:
        u, h = await user("AUDIT D")
        d1 = await dest("AUDIT Beach", 15.01, 74.02)
        r1 = await c.post("/api/v1/support", headers=h, json={"category": "account", "subject": "AUDIT subject",
            "message": "synthetic message body", "contact_email": "leftover@audit.example.com"})
        r2 = await c.post("/api/v1/footprints", headers={**h, "Idempotency-Key": "audit-key-0000009"},
            json=fp_body(d1, 15.01, 74.02, review="synthetic review text"))
        r3 = await c.post("/api/v1/me/delete", headers=h, json={"confirm": "DELETE"})
        rec("account_delete_retained_free_text", support_status=r1.status_code, footprint_status=r2.status_code, delete_status=r3.status_code,
            support_rows_left_with_email_and_message=await scalar("select count(*) from support_requests where user_id is null and contact_email='leftover@audit.example.com' and message<>''"),
            idempotency_rows_left=await scalar("select count(*) from idempotency_keys where scope=:u", u=str(u)),
            idempotency_body_has_review=await scalar("select count(*) from idempotency_keys where scope=:u and response_body->>'review'='synthetic review text'", u=str(u)))
    await dispose_engine()
    json.dump(RESULTS, open(os.path.join(os.environ["AUDIT_TMP"], "C", "probes2.json"), "w"), indent=1, default=str)

asyncio.run(main())
