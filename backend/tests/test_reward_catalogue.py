import asyncio
import json
import os
import uuid
from pathlib import Path
from types import SimpleNamespace

from sqlalchemy import text

from app.domains.creators import points
from tests.conftest import sign_in

URL = "/api/v1/creators/rewards"


async def test_catalogue(client, session):
    assert (await client.get(URL + "/catalogue")).status_code == 401
    user = await sign_in(client)
    headers = user["headers"]
    catalogue = (await client.get(URL + "/catalogue", headers=headers)).json()
    items = catalogue["items"]
    if os.getenv("ROVA_QA_CATALOGUE"):
        Path(os.environ["ROVA_QA_CATALOGUE"]).write_text(json.dumps(catalogue))
    assert [i["price"] for i in items] == [1500, 5000, 10000, 20000]
    uid = await session.scalar(text("SELECT id FROM users LIMIT 1"))
    body = {key: items[0][key] for key in ("code", "price", "conditions")}

    async def order(key):
        return await client.post(URL + "/orders", headers={**headers, "Idempotency-Key": key}, json=body)

    assert (await order(str(uuid.uuid4()))).status_code == 409
    await points.award(session, uid, 1500, "adjustment", "test", "1", "test:credit")
    await session.commit()
    key = str(uuid.uuid4())
    results = await asyncio.gather(order(key), order(key))
    assert [r.status_code for r in results] == [200, 200]
    assert results[0].json()["balance"] == 0
    assert results[0].json()["history"][0]["status"] == "fulfilled"
    assert (await order(str(uuid.uuid4()))).status_code == 409
    assert await session.scalar(text("SELECT count(*) FROM entitlements WHERE source='admin_grant'")) == 1


async def test_reservation(client, session):
    from app.domains.creators.catalogue import Update, fulfil

    user = await sign_in(client)
    uid = await session.scalar(text("SELECT id FROM users LIMIT 1"))
    await points.award(session, uid, 5000, "adjustment", "test", "1", "credit")
    await session.execute(text("UPDATE reward_catalogue SET enabled=true,stock=1 WHERE code='bag'"))
    await session.commit()
    item = (await client.get(URL + "/catalogue", headers=user["headers"])).json()["items"][1]
    body = {k: item[k] for k in ("price", "conditions", "code")}
    response = await client.post(
        URL + "/orders",
        headers={**user["headers"], "Idempotency-Key": str(uuid.uuid4())},
        json={**body, "shipping": "Test address"},
    )
    assert response.json()["reserved"] == 5000
    oid = uuid.UUID(response.json()["history"][0]["id"])
    for _ in range(2):
        await fulfil(oid, Update(status="failed"), SimpleNamespace(user_id=uid), session)
    assert await points.balance(session, uid) == 5000
    await session.execute(text("UPDATE reward_catalogue SET enabled=false,stock=0 WHERE code='bag'"))
    await session.commit()


async def test_limits_and_competing_requests(client, session):
    user = await sign_in(client)
    uid = await session.scalar(text("SELECT id FROM users LIMIT 1"))
    await points.award(session, uid, 1500, "adjustment", "test", "1", "credit")
    await session.commit()
    item = (await client.get(URL + "/catalogue", headers=user["headers"])).json()["items"][0]
    body = {k: item[k] for k in ("price", "conditions", "code")}

    async def send(payload):
        return await client.post(
            URL + "/orders", headers={**user["headers"], "Idempotency-Key": str(uuid.uuid4())}, json=payload
        )

    assert (await send({**body, "price": 1})).status_code == 409
    assert (await send({**body, "balance": 50000})).status_code == 422
    responses = await asyncio.gather(send(body), send(body))
    assert sorted(r.status_code for r in responses) == [200, 409]
    assert await points.balance(session, uid) == 0
    oid = next(r.json()["history"][0]["id"] for r in responses if r.status_code == 200)
    assert (
        await client.get(f"/api/v1/internal/admin/rewards/orders/{oid}/production", headers=user["headers"])
    ).status_code == 403


async def test_plus_stacks_without_overwriting_existing_grants(client, session):
    user = await sign_in(client)
    uid = await session.scalar(text("SELECT id FROM users LIMIT 1"))
    await points.award(session, uid, 3000, "adjustment", "test", "1", "credit")
    await session.commit()
    item = (await client.get(URL + "/catalogue", headers=user["headers"])).json()["items"][0]
    for _ in range(2):
        result = await client.post(
            URL + "/orders",
            headers={**user["headers"], "Idempotency-Key": str(uuid.uuid4())},
            json={k: item[k] for k in ("price", "conditions", "code")},
        )
        assert result.status_code == 200
    periods = (await session.execute(text("SELECT starts_at, ends_at FROM entitlements ORDER BY starts_at"))).all()
    assert len(periods) == 2 and periods[0].ends_at == periods[1].starts_at
