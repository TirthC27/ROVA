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
    t = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=t, base_url="http://test") as c:
        ua, ha = await user("AUDIT A")
        ub, hb = await user("AUDIT B")
        adm, hadm = await user("AUDIT admin", ("admin", "reviewer"))
        for h in (ha, hb):
            r = await c.put("/api/v1/me/consents/community_sharing", headers=h, json={"granted": True, "policy_version": "v1"})
            assert r.status_code == 200, r.text

        # --- duplicate actions
        d1 = await dest("AUDIT Beach One", 15.0100, 74.0200)
        for _ in range(2):
            r = await c.post("/api/v1/footprints", headers=ha, json=fp_body(d1, 15.0100, 74.0200))
        rec("duplicate_footprint_without_idempotency_key", status=r.status_code,
            rows=await scalar("select count(*) from footprints where user_id=:u and destination_id=:d", u=ua, d=d1))
        key = {"Idempotency-Key": "audit-key-0000001"}
        body = fp_body(d1, 15.0100, 74.0200)
        r1 = await c.post("/api/v1/footprints", headers={**hb, **key}, json=body)
        r2 = await c.post("/api/v1/footprints", headers={**hb, **key}, json=body)
        rec("duplicate_footprint_with_idempotency_key", statuses=[r1.status_code, r2.status_code],
            rows=await scalar("select count(*) from footprints where user_id=:u", u=ub), replayed=r2.headers.get("Idempotent-Replayed"))
        for _ in range(2):
            await c.put(f"/api/v1/wishlist/{d1}", headers=ha)
        rec("wishlist_double_save", rows=await scalar("select count(*) from wishlist_items where user_id=:u", u=ua))
        await c.delete(f"/api/v1/wishlist/{d1}", headers=ha)
        tomb = await scalar("select count(*) from wishlist_items where user_id=:u and deleted_at is not null", u=ua)
        await c.put(f"/api/v1/wishlist/{d1}", headers=ha)
        rec("wishlist_tombstone_and_resave", tombstones_after_delete=tomb,
            live_after_resave=await scalar("select count(*) from wishlist_items where user_id=:u and deleted_at is null", u=ua))

        # --- destination deactivated after users attached data to it
        d2 = await dest("AUDIT Fort Two", 15.0200, 74.0300, "fort")
        r = await c.post("/api/v1/footprints", headers=ha, json=fp_body(d2, 15.0200, 74.0300))
        fid = r.json()["id"]
        await c.put(f"/api/v1/wishlist/{d2}", headers=ha)
        before = (await c.get("/api/v1/footprints", headers=ha)).status_code
        r = await c.patch(f"/api/v1/internal/admin/destinations/{d2}", headers=hadm, json={"status": "inactive"})
        lst = await c.get("/api/v1/footprints", headers=ha)
        pat = await c.patch(f"/api/v1/footprints/{fid}", headers=ha, json={"review": "edit"})
        w = await c.get("/api/v1/wishlist", headers=ha)
        rec("inactive_destination_reads", deactivate_status=r.status_code, list_before=before,
            list_footprints_after=lst.status_code, patch_footprint_after=pat.status_code, wishlist_after=w.status_code,
            wishlist_entry_destination=[(i["saved"], i["destination"] is None) for i in w.json()["items"] if i["destination_id"] == str(d2)],
            export_after=(await c.get("/api/v1/me/export", headers=ha)).status_code)
        await sql("update destinations set status='active' where id=:d", d=d2)

        # --- photo lifecycle vs content lifecycle
        m1 = await upload(c, ha, "footprint")
        r = await c.post("/api/v1/footprints", headers=ha, json=fp_body(d2, 15.0200, 74.0300, photo_upload_id=m1, share_with_community=True))
        assert r.status_code == 201, r.text
        f1 = r.json()["id"]
        s0 = (await c.get(f"/api/v1/media/{m1}")).status_code
        await c.delete(f"/api/v1/footprints/{f1}", headers=ha)
        s1 = (await c.get(f"/api/v1/media/{m1}")).status_code
        rec("media_after_footprint_delete", anon_get_before=s0, anon_get_after=s1,
            media_rows=await scalar("select count(*) from media_uploads where id=:i", i=uuid.UUID(m1)),
            status=await scalar("select status from media_uploads where id=:i", i=uuid.UUID(m1)))
        m2 = await upload(c, ha, "footprint")
        await c.post("/api/v1/footprints", headers=ha, json=fp_body(d2, 15.0200, 74.0300, photo_upload_id=m2, share_with_community=True))
        m3 = await upload(c, ha, "local_awareness")
        r = await c.post("/api/v1/local-awareness", headers=ha, json={"category": "food", "location_label": "AUDIT spot",
            "lat": 15.02, "lon": 74.03, "current_lat": 15.02, "current_lon": 74.03, "current_accuracy_m": 10,
            "title": "AUDIT tip", "body": "synthetic", "photo_upload_id": m3})
        la_create = r.status_code
        await c.put("/api/v1/me/consents/community_sharing", headers=ha, json={"granted": False, "policy_version": "v1"})
        rec("media_after_consent_revocation", la_create=la_create,
            community_footprints_left=await scalar("select count(*) from footprints where user_id=:u and visibility='community'", u=ua),
            la_status=await sql("select status from local_awareness_reports where author_user_id=:u", u=ua),
            anon_get_footprint_photo=(await c.get(f"/api/v1/media/{m2}")).status_code,
            anon_get_tip_photo=(await c.get(f"/api/v1/media/{m3}")).status_code)

        # --- denormalised counters after the reacting/voting account is deleted
        uc, hc = await user("AUDIT C")
        await c.put("/api/v1/me/consents/community_sharing", headers=ha, json={"granted": True, "policy_version": "v1"})
        r = await c.post("/api/v1/footprints", headers=ha, json=fp_body(d1, 15.0100, 74.0200, share_with_community=True))
        f2 = r.json()["id"]
        r = await c.post("/api/v1/local-awareness", headers=ha, json={"category": "food", "location_label": "AUDIT spot",
            "lat": 15.01, "lon": 74.02, "current_lat": 15.01, "current_lon": 74.02, "current_accuracy_m": 10,
            "title": "AUDIT tip 2", "body": "synthetic"})
        la2 = r.json()["id"]
        await c.put(f"/api/v1/footprints/{f2}/reactions/helpful", headers=hc)
        await c.put(f"/api/v1/local-awareness/{la2}/vote", headers=hc, json={"value": 1})
        await c.post("/api/v1/support", headers=hc, json={"category": "account", "subject": "AUDIT", "message": "synthetic message", "contact_email": "leftover@audit.invalid"})
        mc = await upload(c, hc, "footprint")
        mkey = await scalar("select storage_key from media_uploads where id=:i", i=uuid.UUID(mc))
        r = await c.post("/api/v1/me/delete", headers=hc, json={"confirm": "DELETE"})
        rec("account_delete_plain_user", status=r.status_code, body=r.text[:200],
            user_rows=await scalar("select count(*) from users where id=:u", u=uc),
            file_left=local_path(mkey).exists(),
            helpful_count=await scalar("select helpful_count from footprints where id=:i", i=uuid.UUID(f2)),
            reaction_rows=await scalar("select count(*) from footprint_reactions where footprint_id=:i", i=uuid.UUID(f2)),
            la_upvotes=await scalar("select upvotes from local_awareness_reports where id=:i", i=uuid.UUID(la2)),
            vote_rows=await scalar("select count(*) from local_awareness_votes where report_id=:i", i=uuid.UUID(la2)),
            support_rows_with_email=await scalar("select count(*) from support_requests where contact_email='leftover@audit.invalid' and user_id is null"),
            idempotency_rows_scoped_to_user=await scalar("select count(*) from idempotency_keys where scope=:u", u=str(uc)),
            audit_rows_with_user_id=await scalar("select count(*) from audit_events where actor_id=:u", u=str(uc)))

        # --- account deletion of a creator with referrals, ledger, reward order and purchase (FK/trigger order)
        cr, hcr = await user("AUDIT creator")
        ref, _ = await user("AUDIT referred")
        app_id, cid = uuid.uuid4(), uuid.uuid4()
        await sql("""insert into creator_applications(id,user_id,full_name,contact_email,x_handle,audience_range,terms_version,status)
            values (:a,:u,'AUDIT','audit@audit.invalid','x','under_1k','v1','approved')""", a=app_id, u=cr)
        await sql("insert into creators(id,user_id,application_id,referral_code) values (:c,:u,:a,'ROVA-AUDIT1')", c=cid, u=cr, a=app_id)
        await sql("insert into entitlements(id,user_id,source,creator_id,status,is_paid,starts_at) values (gen_random_uuid(),:u,'creator_grant',:c,'active',false,now())", u=cr, c=cid)
        await sql("insert into referral_attributions(id,creator_id,referred_user_id) values (gen_random_uuid(),:c,:r)", c=cid, r=ref)
        await sql("insert into points_ledger(user_id,delta,reason,source_type,source_id,idempotency_key) values (:u,2000,'adjustment','t','t','audit:a')", u=cr)
        await sql("insert into points_ledger(user_id,delta,reason,source_type,source_id,idempotency_key,reverses_entry_id) select :u,-2000,'reversal','t','t','audit:r',id from points_ledger where idempotency_key='audit:a'", u=cr)
        ent = uuid.uuid4()
        await sql("insert into entitlements(id,user_id,source,status,is_paid,starts_at,ends_at) values (:e,:u,'admin_grant','active',false,now(),now()+interval '30 days')", e=ent, u=cr)
        oid = uuid.uuid4()
        await sql("insert into reward_orders(id,user_id,code,price,request_key,request_hash,status,entitlement_id) values (:o,:u,'plus',1500,gen_random_uuid(),'h','fulfilled',:e)", o=oid, u=cr, e=ent)
        await sql("insert into reward_events(order_id,actor,status) values (:o,:u,'requested')", o=oid, u=cr)
        append_only = await err("delete from points_ledger where idempotency_key='audit:r'")
        r = await c.post("/api/v1/me/delete", headers=hcr, json={"confirm": "DELETE"})
        rec("account_delete_creator", status=r.status_code, body=r.text[:200], append_only_without_guc=append_only,
            leftovers={t: await scalar(f"select count(*) from {t}") for t in ("creators", "creator_applications", "referral_attributions", "points_ledger", "reward_orders", "reward_events")},
            referred_user_kept=await scalar("select count(*) from users where id=:u", u=ref))

        # --- content-integrity constraints relevant to seeding
        rec("constraint_community_footprint_requires_verified_visit", result=await err(
            """insert into footprints(id,user_id,destination_id,visited_at,location_verified,visibility)
               values (gen_random_uuid(),:u,:d,now(),false,'community')""", u=ub, d=d1))
        rec("constraint_media_purpose_avatar", result=await err(
            """insert into media_uploads(id,owner_user_id,purpose,storage_key,content_type,width,height,size_bytes,sha256)
               values (gen_random_uuid(),:u,'avatar','media/x.jpg','image/jpeg',1,1,1,repeat('a',64))""", u=ub))
        rec("constraint_auth_provider_editorial", result=await err(
            "insert into auth_identities(id,user_id,provider,subject) values (gen_random_uuid(),:u,'editorial','e1')", u=ub))
        rec("user_without_identity_allowed", result=await err("insert into users(id,display_name) values (gen_random_uuid(),'AUDIT editorial')"))

        # --- coordinates
        rec("coords_order", st_x_st_y=await sql("select ST_X(location::geometry), ST_Y(location::geometry) from destinations where id=:d", d=d1))
        rec("coords_out_of_range_insert", result=await err(
            """insert into destinations(id,name,category,location,country_code,source_id,source_ref)
               values (gen_random_uuid(),'AUDIT swapped','beach',ST_GeogFromText('SRID=4326;POINT(15.0 174.0)'),'IN',:s,'swapped')""", s=SRC),
            stored=await sql("select ST_AsText(location::geometry) from destinations where source_ref='swapped'"))
        rec("coords_swapped_in_range_insert", result=await err(
            """insert into destinations(id,name,category,location,country_code,source_id,source_ref)
               values (gen_random_uuid(),'AUDIT swapped2','beach',ST_GeogFromText('SRID=4326;POINT(15.0 74.0)'),'IN',:s,'swapped2')""", s=SRC))
        await sql("delete from destinations where source_ref in ('swapped','swapped2')")
        r = await c.get("/api/v1/destinations", params={"lat": 91, "lon": 0})
        r2 = await c.get("/api/v1/destinations", params={"lat": "nan", "lon": 0})
        rec("api_rejects_invalid_coordinates", lat91=r.status_code, nan=r2.status_code)
        for label, bbox in (("normal", "74.0,15.0,74.1,15.1"), ("width_200_deg", "-100,15.0,100,15.02"), ("width_360_deg", "-180,15.0,180,15.01")):
            r = await c.get("/api/v1/destinations", params={"bbox": bbox, "limit": 50})
            rec("bbox_" + label, bbox=bbox, status=r.status_code,
                items=len(r.json().get("items", [])) if r.status_code == 200 else r.text[:160],
                expected_contains_d1=True)

        # --- duplicate places across sources (Wikidata ingestion after OSM catalogue), mocked transport
        osm = uuid.uuid4()
        await sql("insert into data_sources(id,key,name,kind,license_name,attribution_text) values (:i,'osm-destinations','OSM audit','destinations','ODbL 1.0','audit')", i=osm)
        await dest("AUDIT Duplicate Falls", 15.3144, 74.3143, "waterfall", source=osm, ref="way/999")
        def handler(req):
            if "query.wikidata.org" in req.url.host:
                return httpx.Response(200, json={"results": {"bindings": [{
                    "item": {"value": "http://www.wikidata.org/entity/Q999999"}, "itemLabel": {"value": "AUDIT Duplicate Falls"},
                    "coord": {"value": "Point(74.3143 15.3144)"}, "class": {"value": "http://www.wikidata.org/entity/Q34038"},
                    "cc": {"value": "IN"}}]}})
            return httpx.Response(200, json={})
        async with get_sessionmaker()() as s, httpx.AsyncClient(transport=httpx.MockTransport(handler)) as mc_:
            await ingest_bbox(s, (74.0, 15.0, 74.5, 15.5), client=mc_)
            await s.commit()
        rec("wikidata_ingest_after_osm_same_place", rows_with_same_name_and_point=await scalar(
            "select count(*) from destinations where name='AUDIT Duplicate Falls' and status='active'"))

        # --- nearest-200 candidate cap for Nearby Favourites
        await sql("""insert into destinations(id,name,category,location,country_code,source_id,source_ref)
            select gen_random_uuid(),'AUDIT filler '||g,'park',ST_SetSRID(ST_MakePoint(75.0 + (g%20)*0.0001, 16.0 + (g/20)*0.0001),4326)::geography,'IN',:s,'filler-'||g
            from generate_series(1,220) g""", s=SRC)
        fav = await dest("AUDIT favourite 5km", 16.045, 75.0, "beach")
        for i in range(4):
            u, _h = await user(f"AUDIT fan {i}")
            await sql("insert into wishlist_items(user_id,destination_id) values (:u,:d)", u=u, d=fav)
        r = await c.get("/api/v1/explore", params={"lat": 16.0, "lon": 75.0, "radius_m": 25000})
        sec = {s["key"]: s for s in r.json()["sections"]}
        rec("explore_favourite_beyond_200_nearest", status=r.status_code,
            favourites=[i["name"] for i in sec["nearby_favourites"]["items"]],
            availability=sec["nearby_favourites"]["availability"],
            favourite_distance_m=await scalar("select ST_Distance(location, ST_SetSRID(ST_MakePoint(75.0,16.0),4326)::geography) from destinations where id=:d", d=fav))

        # --- search does not look at alternative or localised names
        await sql("update destinations set alt_names=array['Zzyzxbeach'], localized_names='{\"hi\":\"ऑडिट\"}'::jsonb where id=:d", d=d1)
        r = await c.get("/api/v1/search", params={"q": "Zzyzxbeach"})
        r2 = await c.get("/api/v1/search", params={"q": "ऑडिट"})
        rec("search_alt_and_localized_names", alt_hits=len(r.json()["items"]), localized_hits=len(r2.json()["items"]))
    await dispose_engine()
    json.dump(RESULTS, open(os.path.join(os.environ["AUDIT_TMP"], "C", "probes.json"), "w"), indent=1, default=str)

asyncio.run(main())
