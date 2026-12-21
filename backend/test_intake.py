from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
from fastapi.testclient import TestClient
from api import app, connect

client = TestClient(app)
url = "/v1/trades"


def execution():
    return dict(
        source="SIM-FEED",
        execution_id="SIM-" + uuid4().hex.upper(),
        account="SIM-A1",
        counterparty="SIM-P1",
        symbol="SIM-ALFA",
        side="BUY",
        quantity=100,
        price="12.34",
        currency="USD",
        executed_at="2026-06-05T14:30:00Z",
    )


def post(key, body):
    return client.post(url, json=body, headers={"Idempotency-Key": key})


def test_concurrent():
    body = execution()
    key = uuid4().hex
    with ThreadPoolExecutor(20) as pool:
        responses = list(pool.map(lambda _: post(key, body), range(20)))
    assert sorted(r.status_code for r in responses) == [200] * 19 + [202]
    uid = responses[0].json()["id"]
    assert all(r.json()["id"] == uid for r in responses)
    assert (
        post(
            uuid4().hex,
            dict(body, price="12.3400", executed_at="2026-06-05T10:30:00-04:00"),
        ).status_code
        == 200
    )
    assert post(key, execution()).status_code == 409
    assert post(uuid4().hex, dict(body, quantity=101)).status_code == 409
    assert client.get(f"{url}/{uid}").json()["execution"]["quantity"] == 100
    assert len(client.get(f"{url}/{uid}/events").json()["items"]) == 1
    with connect() as db:
        assert (
            db.execute(
                "SELECT count(*) AS n FROM receipts WHERE trade_id=%s", (uid,)
            ).fetchone()["n"]
            == 2
        )


def test_validation():
    key = uuid4().hex
    body = execution()
    for bad in (
        dict(quantity=0),
        dict(extra=True),
        dict(price=1.1),
        dict(price="0"),
        dict(price="1.23456"),
        dict(account="REAL"),
    ):
        assert post(key, dict(body, **bad)).status_code == 422
    assert post(key, body).status_code == 202
    assert client.get(f"{url}/{uuid4()}").status_code == 404
    assert client.get("/docs").status_code == 200
    assert client.get("/static/swagger-ui-bundle.js").status_code == 200


def test_page():
    for _ in range(2):
        post(uuid4().hex, execution())
    page = client.get(url + "?limit=1&status=RECEIVED").json()
    following = client.get(
        url, params=dict(cursor=page["next_cursor"], limit=1, status="RECEIVED")
    ).json()
    assert following["items"][0]["id"] != page["items"][0]["id"]
