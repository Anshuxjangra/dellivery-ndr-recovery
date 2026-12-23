from unittest.mock import AsyncMock

import httpx
import pytest

from app.integrations.tms.client import BASE, TMS, matches
from app.privacy.vault import digest


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr("app.integrations.tms.client.pause", AsyncMock())
    return TMS("sample", AsyncMock())


async def test_pages(client, respx_mock):
    for page in [1, 2]:
        respx_mock.get(
            BASE + "ndr", params={"page": page, "per_page": 50, "status": "open"}
        ).mock(
            side_effect=[
                httpx.Response(429, headers={"Retry-After": "1"}),
                httpx.Response(500),
                httpx.Response(
                    200,
                    json={
                        "data": [{"awb": str(page)}],
                        "next_page": 2 if page == 1 else None,
                    },
                ),
            ]
        )
    assert [i["awb"] async for i in client.feed()] == ["1", "2"]
    assert client.limit.await_count == 6


@pytest.mark.parametrize("lost", [httpx.ReadTimeout("lost"), httpx.Response(503)])
async def test_verify(client, respx_mock, lost):
    url = BASE + "shipments/D"
    route = respx_mock.post(url + "/reattempt").mock(side_effect=[lost])
    d = {"date": "2026-12-24", "slot": "morning"}
    respx_mock.get(url).respond(json={"next_attempt": d})
    audit = AsyncMock()
    assert await client.write("D", "reattempt", d, "stable", audit)
    assert route.call_count == 1
    audit.assert_awaited_with("tms_reconciled")


async def test_retry(client, respx_mock):
    url = BASE + "shipments/D"
    route = respx_mock.post(url + "/rto").mock(
        side_effect=[
            httpx.Response(500),
            httpx.Response(200, json={"status": "RTO_CONFIRMED"}),
        ]
    )
    respx_mock.get(url).respond(json={"status": "NDR"})
    assert await client.write("D", "rto", {}, "stable", AsyncMock())
    assert [i.request.method for i in respx_mock.calls] == ["POST", "GET", "POST"]
    assert {i.request.headers["Idempotency-Key"] for i in route.calls} == {"stable"}


async def test_unverifiable(client, respx_mock):
    url = BASE + "shipments/D"
    route = respx_mock.post(url + "/rto").respond(500)
    respx_mock.get(url).respond(503)
    assert not await client.write("D", "rto", {}, "stable", AsyncMock())
    assert route.call_count == 1


def test_compare():
    assert matches({"payment_mode": "PREPAID_PENDING"}, "payment-mode", {})
    assert not matches(
        {"address": {"line1": "12"}}, "address", {"line1": "12", "landmark": "Park"}
    )
    assert digest("A", {"x": 1, "y": 2}) == digest("A", {"y": 2, "x": 1})


@pytest.mark.parametrize(
    "state",
    [
        {"next_attempt": {"slot": "afternoon", "date": "2026-12-24"}},
        {"opted_out": True},
        {"status": "RTO_CONFIRMED"},
        {"status": "DELIVERED"},
        {"awb": "wrong"},
    ],
)
async def test_conflicting_dispatch_state_blocks_retry(client, respx_mock, state):
    url = BASE + "shipments/D"
    route = respx_mock.post(url + "/reattempt").respond(500)
    respx_mock.get(url).respond(json=state)
    assert not await client.write(
        "D", "reattempt", {"date": "2026-12-24", "slot": "morning"}, "same", AsyncMock()
    )
    assert route.call_count == 1
