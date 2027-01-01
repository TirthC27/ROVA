from __future__ import annotations

from tests import factories as f
from tests.conftest import consent, sign_in

# Real-world coordinates are used only as geometry for TEST rows (no real names, photos or attributes).
COLA = (15.0469, 73.9750)
AGONDA = (15.0419, 73.9867)  # ~1.3 km from COLA
FAR = (15.5, 73.8)  # ~50 km away


async def test_radius_query_orders_by_true_distance(client, session):
    a = await f.destination(session, "A", *COLA)
    b = await f.destination(session, "B", *AGONDA, category="bay")
    await f.destination(session, "Far", *FAR)
    r = await client.get("/api/v1/destinations", params={"lat": COLA[0], "lon": COLA[1], "radius_m": 5000})
    assert r.status_code == 200, r.text
    items = r.json()["items"]
    assert [i["id"] for i in items] == [str(a), str(b)]
    assert items[0]["distance_m"] < 1
    assert 1100 < items[1]["distance_m"] < 1500  # PostGIS geography (metres), not degrees
    assert items[0]["primary_photo"] is None  # no fabricated photo
    assert items[0]["crowd"]["status"] == "unavailable"


async def test_cursor_pagination_is_stable(client, session):
    ids = [await f.destination(session, f"P{i}", COLA[0] + i * 0.001, COLA[1]) for i in range(7)]
    seen, cursor = [], None
    while True:
        params = {"lat": COLA[0], "lon": COLA[1], "radius_m": 5000, "limit": 3}
        if cursor:
            params["cursor"] = cursor
        page = (await client.get("/api/v1/destinations", params=params)).json()
        seen += [i["id"] for i in page["items"]]
        cursor = page["next_cursor"]
        if not cursor:
            break
    assert seen == [str(i) for i in ids]
    bad = await client.get("/api/v1/destinations", params={"lat": 1, "lon": 1, "cursor": "%%%"})
    assert bad.status_code == 400 and bad.json()["code"] == "invalid_cursor"


async def test_explore_never_assumes_location(client, session):
    await f.destination(session, "A", *COLA)
    r = await client.get("/api/v1/explore")
    assert r.status_code == 200
    body = r.json()
    assert body["origin"] is None
    assert all(s["availability"]["reason"] == "location_not_provided" and s["items"] == [] for s in body["sections"])
    assert body["hidden_gems"] == "plus_required"


async def test_nearby_favourites_need_minimum_cohort(client, session):
    d = await f.destination(session, "Fav", *COLA)
    users = [await sign_in(client, f"fav{i}") for i in range(3)]
    for u in users[:2]:
        assert (await client.put(f"/api/v1/wishlist/{d}", headers=u["headers"])).status_code == 200
    ex = (await client.get("/api/v1/explore", params={"lat": COLA[0], "lon": COLA[1]})).json()
    fav = ex["sections"][0]
    assert fav["availability"]["reason"] == "insufficient_community_signal" and fav["items"] == []
    await client.put(f"/api/v1/wishlist/{d}", headers=users[2]["headers"])
    ex = (await client.get("/api/v1/explore", params={"lat": COLA[0], "lon": COLA[1]})).json()
    assert [i["id"] for i in ex["sections"][0]["items"]] == [str(d)]


async def test_theme_preference_orders_discovery(client, session):
    beach = await f.destination(session, "Beach", COLA[0] + 0.01, COLA[1], "beach")
    peak = await f.destination(session, "Peak", COLA[0] + 0.001, COLA[1], "mountain_peak")
    u = await sign_in(client, "theme")
    await client.patch("/api/v1/me/preferences", json={"travel_theme": "beach"}, headers=u["headers"])
    ex = (await client.get("/api/v1/explore", params={"lat": COLA[0], "lon": COLA[1]}, headers=u["headers"])).json()
    disc = ex["sections"][1]
    assert disc["ranking_basis"] == "theme_then_distance"
    assert [i["id"] for i in disc["items"]][:2] == [str(beach), str(peak)]


async def test_destination_detail_related_and_navigation(client, session):
    a = await f.destination(
        session, "A", *COLA, photo=True, hours=[{"day": d, "open": "00:00", "close": "23:59"} for d in range(7)]
    )
    b = await f.destination(session, "B", *AGONDA, category="island")  # same similarity group 'coast'
    await f.destination(session, "Fort", *AGONDA, category="fort")
    r = await client.get(f"/api/v1/destinations/{a}")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["photos"][0]["attribution"]["license_name"] == "CC BY-SA 4.0"
    assert d["provenance"]["source_name"].startswith("TEST")
    assert [x["id"] for x in d["related"]] == [str(b)]
    assert d["navigation"]["geo_uri"].startswith("geo:") and d["navigation"]["offline_routing_available"] is False
    assert d["opening_hours"]["status"] == "verified" and d["in_wishlist"] is None
    assert (await client.get("/api/v1/destinations/00000000-0000-0000-0000-000000000000")).status_code == 404


async def test_search_places_and_destinations(client, session):
    await f.place(session, "South Goa", 15.2, 74.05)
    await f.destination(session, "Cola Beach", *COLA)
    r = await client.get("/api/v1/search", params={"q": "TEST cola"})
    assert r.status_code == 200
    assert r.json()["items"][0]["type"] == "destination"
    r = await client.get("/api/v1/search", params={"q": "south goa", "type": "place"})
    assert r.json()["items"][0]["place"]["name"] == "TEST South Goa"
    assert (await client.get("/api/v1/search", params={"q": "a"})).status_code == 422
    # LIKE wildcards are escaped
    assert (await client.get("/api/v1/search", params={"q": "%%%%"})).json()["items"] == []


async def test_hidden_gems_are_plus_only(client, session):
    await f.destination(session, "Gem", *COLA, hidden_gem=True)
    u = await sign_in(client, "free")
    r = await client.get("/api/v1/explore/hidden-gems", params={"lat": COLA[0], "lon": COLA[1]}, headers=u["headers"])
    assert r.status_code == 403 and r.json()["code"] == "plus_required"
    assert (await client.get("/api/v1/explore/hidden-gems")).status_code == 401


async def test_bbox_and_radius_validation(client):
    r = await client.get("/api/v1/crowds/conditions", params={"bbox": "10,10,5,5"})
    assert r.status_code == 422 and r.json()["field_errors"][0]["field"] == "bbox"
    r = await client.get("/api/v1/crowds/conditions", params={"bbox": "0,0,10,10"})
    assert r.status_code == 422
    r = await client.get("/api/v1/destinations", params={"lat": 95, "lon": 0})
    assert r.status_code == 422


# --- Local Awareness --------------------------------------------------------------------------


async def test_local_awareness_flow(client, session):
    boundary = "MULTIPOLYGON(((73.9 14.9, 74.2 14.9, 74.2 15.4, 73.9 15.4, 73.9 14.9)))"
    pid = await f.place(session, "South Goa", 15.2, 74.05, boundary)
    author = await sign_in(client, "author", name="Ravi")
    voter = await sign_in(client, "voter")
    post = {
        "category": "transport",
        "title": "Taxi overcharge",
        "sticker_id": "taxi",
        "body": "Taxi asked 800. Bus was 50.",
        "location_label": "Margao station",
        "lat": 15.2736,
        "lon": 73.9580,
        "current_lat": 15.2740,
        "current_lon": 73.9590,
        "current_accuracy_m": 20,
    }
    r = await client.post("/api/v1/local-awareness", json=post, headers=author["headers"])
    assert r.status_code == 403 and r.json()["code"] == "consent_required"
    await consent(client, author, "community_sharing")
    for invalid in ({"sticker_id": "unknown"}, {"body": "x" * 81}):
        invalid_response = await client.post(
            "/api/v1/local-awareness", json={**post, **invalid}, headers=author["headers"]
        )
        assert invalid_response.status_code == 422
    far = {**post, "current_lat": 18.5, "current_lon": 73.8}
    r = await client.post("/api/v1/local-awareness", json=far, headers=author["headers"])
    assert r.status_code == 422 and r.json()["code"] == "location_not_verified"
    r = await client.post("/api/v1/local-awareness", json=post, headers=author["headers"])
    assert r.status_code == 201, r.text
    item = r.json()
    assert item["sticker_id"] == "taxi"
    assert item["place"]["id"] == str(pid) and item["author"]["display_name"] == "Ravi"
    assert item["location"] == {"lat": 15.274, "lon": 73.958}  # coarsened
    assert "current_lat" not in item

    feed = (await client.get("/api/v1/local-awareness", params={"place_id": str(pid)})).json()
    assert [c["code"] for c in feed["categories"]] == ["transport", "expenses", "food"]
    assert feed["coverage"] == "community_reports" and len(feed["items"]) == 1
    assert (await client.get("/api/v1/local-awareness", params={"place_id": str(pid), "category": "food"})).json()[
        "items"
    ] == []
    assert (
        await client.get("/api/v1/local-awareness", params={"place_id": str(pid), "category": "experiences"})
    ).status_code == 422

    rid = item["id"]
    assert (
        await client.put(f"/api/v1/local-awareness/{rid}/vote", json={"value": 1}, headers=author["headers"])
    ).status_code == 403
    v = await client.put(f"/api/v1/local-awareness/{rid}/vote", json={"value": 1}, headers=voter["headers"])
    assert v.json() == {"up": 1, "down": 0, "my_vote": 1}
    v = await client.put(f"/api/v1/local-awareness/{rid}/vote", json={"value": -1}, headers=voter["headers"])
    assert v.json() == {"up": 0, "down": 1, "my_vote": -1}

    for i in range(3):
        flagger = voter if i == 0 else await sign_in(client, f"flag{i}")
        assert (
            await client.post(
                f"/api/v1/local-awareness/{rid}/flags", json={"reason": "spam"}, headers=flagger["headers"]
            )
        ).status_code == 204
    assert (await client.get("/api/v1/local-awareness", params={"place_id": str(pid)})).json()["items"] == []

    # revoking community sharing removes the author's posts
    r2 = await client.post(
        "/api/v1/local-awareness",
        json={**post, "title": "Cash only here", "category": "expenses"},
        headers=author["headers"],
    )
    assert r2.status_code == 201
    await consent(client, author, "community_sharing", granted=False)
    assert (await client.get("/api/v1/local-awareness", params={"lat": 15.27, "lon": 73.96})).json()["items"] == []


async def test_local_awareness_idempotent_post(client, session):
    u = await sign_in(client, "idem")
    await consent(client, u, "community_sharing")
    post = {
        "category": "food",
        "title": "Fish thali",
        "body": "Fair prices near the market.",
        "location_label": "Market",
        "lat": 15.27,
        "lon": 73.95,
        "current_lat": 15.27,
        "current_lon": 73.95,
        "current_accuracy_m": 10,
    }
    h = {**u["headers"], "Idempotency-Key": "abcdef123456"}
    r1 = await client.post("/api/v1/local-awareness", json=post, headers=h)
    r2 = await client.post("/api/v1/local-awareness", json=post, headers=h)
    assert r1.status_code == r2.status_code == 201
    assert r1.json()["id"] == r2.json()["id"] and r2.headers.get("idempotent-replayed") == "true"
    r3 = await client.post("/api/v1/local-awareness", json={**post, "title": "Different"}, headers=h)
    assert r3.status_code == 422 and r3.json()["code"] == "idempotency_key_reused"
    rows = await f.raw(session, "select count(*) from local_awareness_reports")
    assert rows[0][0] == 1


async def test_awareness_free_region_window_precedes_filters_and_paging(client, session, monkeypatch):
    author = await sign_in(client, "regional-author")
    await consent(client, author, "community_sharing")
    for i in range(6):
        tip = {
            "category": "food" if i == 0 else "transport",
            "title": f"Regional advice {i}",
            "body": "x" * 80,
            "location_label": "Margao station",
            "lat": 15.2736,
            "lon": 73.9580,
            "current_lat": 15.2740,
            "current_lon": 73.9590,
            "current_accuracy_m": 20,
        }
        result = await client.post("/api/v1/local-awareness", json=tip, headers=author["headers"])
        assert result.status_code == 201, result.text
    params = {"lat": 15.2740, "lon": 73.9590}
    url = "/api/v1/local-awareness"
    first = (await client.get(url, params={**params, "limit": 3})).json()
    last = (await client.get(url, params={**params, "cursor": first["next_cursor"]})).json()
    assert len(first["items"]) == 3 and len(last["items"]) == 2
    assert last["next_cursor"] is None
    assert not (await client.get(url, params={**params, "category": "food"})).json()["items"]
    assert not (await client.get(url, params={"lat": 18.5, "lon": 73.8})).json()["items"]

    async def plus(*args):
        return True

    monkeypatch.setattr("app.domains.discovery.local_awareness.has_active_plus", plus)
    full = await client.get(url, params=params, headers=author["headers"])
    assert len(full.json()["items"]) == 6


async def test_short_search_matches_by_prefix_and_longer_queries_stay_fuzzy(client, session):
    """Batch 2 search semantics: under 3 characters, name prefix only (exact names included); from 3, fuzzy."""
    await f.destination(session, "Go", 15.5, 73.8)  # stored as "TEST Go"
    await f.destination(session, "Old Goa Church", 15.5, 73.9)
    for name in ("Te Beach", "Tea Garden"):
        await f.destination(session, name, 15.6, 73.8)

    async def names(q: str) -> list[str]:
        r = await client.get("/api/v1/search", params={"q": q, "type": "destination"})
        assert r.status_code == 200, r.text
        return [i["destination"]["name"] for i in r.json()["items"]]

    short = await names("te")
    assert short and all(n.lower().startswith("te") for n in short)
    assert await names("TEST Go") and (await names("TEST Go"))[0] == "TEST Go"  # exact match first
    assert "TEST Old Goa Church" in await names("goa church")  # fuzzy, not prefix: still found
    assert "TEST Tea Garden" in await names("tea gardn")  # misspelling: still found


async def test_search_ranking_cache_rereads_rows_and_respects_deactivation(client, session):
    from app.core import metrics

    keep = await f.destination(session, "Cachetest Fort", 15.5, 73.8)
    gone = await f.destination(session, "Cachetest Fortress", 15.5, 73.81)

    async def ids() -> list[str]:
        r = await client.get("/api/v1/search", params={"q": "cachetest", "type": "destination"})
        assert r.status_code == 200, r.text
        return [i["destination"]["id"] for i in r.json()["items"]]

    metrics.registry.reset()
    first = await ids()
    assert {str(keep), str(gone)} <= set(first)
    await f.raw(session, "update destinations set status = 'inactive' where id = :i", i=gone)
    await session.commit()
    second = await ids()
    assert str(gone) not in second and str(keep) in second  # cached ranking, rows re-read from the database
    assert metrics.registry.counters["search_cache_hit"] == 1


async def test_knn_search_adds_prefix_matches_below_the_similarity_threshold(session):
    """3-5 characters (KNN path) with fewer similar names than requested: prefix matches whose similarity is below the
    threshold are appended after the similar ones, as in the single query this replaces."""
    from sqlalchemy import func, select

    from app.domains.discovery import service

    exact = await f.destination(session, "x", 15.5, 73.8)
    long_ = await f.destination(session, "y", 15.5, 73.8)
    await f.raw(session, "update destinations set name = 'zqxw' where id = :i", i=exact)
    await f.raw(session, "update destinations set name = 'zqxw' || repeat('abcdefgh', 6) where id = :i", i=long_)
    await session.commit()
    sim = await session.scalar(select(func.similarity("zqxw" + "abcdefgh" * 6, "zqxw")))
    assert sim < 0.3  # below pg_trgm's default threshold: only the prefix rule can find it
    ranked = await service._ranked_destination_ids(session, "zqxw", True, 21)
    assert [i for i, _ in ranked] == [exact, long_]


async def test_search_cache_is_bounded_by_stored_ids(session, monkeypatch):
    from app.domains.discovery import service

    monkeypatch.setattr(service, "SEARCH_CACHE_MAX_IDS", 5)
    for i in range(4):
        await f.destination(session, f"Boundtest {i}", 15.5, 73.8)
    for q in ("boundtest", "test bound", "test boundt"):
        await service._ranked_destination_ids(session, q, True, 21)
    assert service._search_cache_ids[0] <= 5
    assert sum(len(v[1]) for v in service._search_cache.values()) == service._search_cache_ids[0]
