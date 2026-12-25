import asyncio
import os
import secrets

import httpx
import pytest
from sqlalchemy import text

from app.db.repo import engine, rows
from app.integrations.tms.client import BASE
from app.main import app
from app.services.worker import sweep

pytestmark = pytest.mark.skipif(
    not os.getenv("TEST_DATABASE_URL"), reason="requires migrated test PostgreSQL"
)


async def test_end_to_end(respx_mock, monkeypatch):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test", timeout=10
    ) as h:
        prefix = "/api/eval/conversations"
        key = secrets.token_urlsafe()

        async def start():
            awb = secrets.token_hex(8)
            n = {
                "awb": awb,
                "brand": "Test",
                "reason_code": "ADDRESS_ISSUE",
                "customer": {"preferred_language": "hi"},
                "address": {"city": "Delhi"},
            }
            respx_mock.get(
                BASE + "ndr",
                params={"awb": awb, "page": 1, "per_page": 50},
                headers={"Authorization": "Bearer " + key},
            ).respond(json={"data": [n], "next_page": None})
            r = await h.post(prefix, json={"awb": awb, "tms_api_key": key})
            assert set(r.json()) == {"conversation_id", "messages"}, r.text
            return r.json()["conversation_id"], BASE + "shipments/" + awb

        async def send(i, msg):
            r = await h.post(prefix + "/" + i + "/messages", json={"text": msg})
            assert r.status_code == 200, r.text
            return r.json()["messages"]

        i, url = await start()
        assert await send(i, "Flat 2, Main Road, near park, pin 11000")
        respx_mock.get(BASE + "pincodes/110099").respond(json={"serviceable": False})
        rejected = await send(i, "110099")
        assert "सेवा" in rejected[0]["text"]
        respx_mock.get(BASE + "pincodes/110001").respond(json={"serviceable": True})
        assert "110001" in (await send(i, "110001"))[0]["text"]
        route = respx_mock.post(url + "/address").respond(
            json={
                "address": {
                    "city": "Delhi",
                    "line1": "Flat 2, Main Road",
                    "landmark": "park",
                    "pincode": "110001",
                }
            }
        )
        result = await asyncio.gather(send(i, "yes"), send(i, "yes"))
        assert route.call_count == 1 and sum(map(len, result)) == 1
        # Withdrawing contact permission must preserve the confirmed address outcome.
        respx_mock.post(url + "/opt-out").respond(json={"opted_out": True})
        assert not await send(i, "STOP")
        j, url = await start()
        assert await send(j, "pay online")
        path = "/api/ops/threads/" + j + "/takeover"
        assert (await h.post(path)).status_code == 401
        assert (
            await h.post(
                path, headers={"Authorization": "Bearer " + os.environ["OPS_TOKEN"]}
            )
        ).status_code == 200
        assert not await send(j, "yes")
        desk = path.replace("/takeover", "/messages")

        async def answer():
            return await h.post(
                desk,
                json={"text": "I can help with this shipment."},
                headers={"Authorization": "Bearer " + os.environ["OPS_TOKEN"]},
            )

        assert (await answer()).status_code == 200
        stop = respx_mock.post(url + "/opt-out").respond(json={"opted_out": True})
        for m in ["STOP", "STOP", "hello"]:
            assert not await send(j, m)
        assert stop.call_count == 1
        assert (await answer()).status_code == 409
        k, _ = await start()
        for _ in range(3):
            async with engine.begin() as c:
                await c.execute(
                    text(
                        "UPDATE threads SET updated=now()-interval '1 hour' WHERE id=:i"
                    ),
                    {"i": k},
                )
            await sweep()
        async with engine.begin() as c:
            events = await rows(
                c, "SELECT event FROM timeline_events WHERE conversation_id=:i", i=k
            )
            assert [x["event"] for x in events] == [
                "ndr_ingested",
                "outbound_sent",
                "outbound_sent",
                "human_takeover",
            ]
        # Simulate termination after remote success but before local commit.
        from unittest.mock import AsyncMock

        from app.db.repo import reserve
        from app.integrations.tms.client import TMS
        from app.services.orchestrator import recover_one

        crash, url = await start()
        await send(crash, "cancel it")
        with monkeypatch.context() as m:
            m.setattr(TMS, "write", AsyncMock(side_effect=RuntimeError("interrupted")))
            response = await h.post(
                prefix + "/" + crash + "/messages", json={"text": "yes"}
            )
            assert response.status_code == 503
        check = respx_mock.get(url).respond(json={"status": "RTO_CONFIRMED"})
        await asyncio.gather(recover_one(crash), recover_one(crash))
        assert check.call_count == 1
        async with engine.begin() as c:
            ledger = await rows(
                c,
                "SELECT state FROM tms_write_ledger WHERE conversation_id=:i",
                i=crash,
            )
            assert ledger == [{"state": "COMMITTED"}]
        # A desk review can establish success later, but must never write again.
        review_id, url = await start()
        await send(review_id, "cancel it")
        with monkeypatch.context() as m:
            m.setattr(TMS, "write", AsyncMock(return_value=False))
            await send(review_id, "yes")
        verify_url = f"/api/ops/threads/{review_id}/verify"
        assert (await h.post(verify_url)).status_code == 401
        auth = {"Authorization": "Bearer " + os.environ["OPS_TOKEN"]}
        awb = url.split("/")[-1]
        reads = respx_mock.get(url).mock(
            side_effect=[
                httpx.Response(200, json={"awb": awb, "status": "NDR"}),
                httpx.Response(200, json={"awb": awb, "status": "RTO_CONFIRMED"}),
            ]
        )
        assert (await h.post(verify_url, headers=auth)).json() == {
            "confirmed": 0,
            "remaining": 1,
        }
        assert (await h.post(verify_url, headers=auth)).json() == {
            "confirmed": 1,
            "remaining": 0,
        }
        assert (await h.post(verify_url, headers=auth)).json() == {
            "confirmed": 0,
            "remaining": 0,
        }
        assert reads.call_count == 2
        # A semantic intent can only create a proposal. The timeline is private.
        semantic, url = await start()
        pay = respx_mock.post(url + "/payment-mode").respond(
            json={"payment_mode": "PREPAID_PENDING"}
        )
        assert (
            "prepaid"
            in (await send(semantic, "I prefer paying with my debit card"))[0][
                "text"
            ].lower()
        )
        assert not pay.called
        detail = await h.get("/api/ops/threads/" + semantic, headers=auth)
        assert "minilm_payment-mode" in detail.text
        assert "minilm" not in (await h.get("/api/chat/" + semantic)).text
        assert await send(semantic, "yes")
        assert not await send(semantic, "yes")
        assert pay.call_count == 1
        # Only the first 24 callers should reserve the current window.
        tenant = secrets.token_hex()
        await asyncio.gather(*(reserve(tenant) for _ in range(24)))
        with pytest.raises(TimeoutError):
            await asyncio.wait_for(reserve(tenant), 0.1)
        queue = await h.get(
            "/api/ops/queue",
            headers={"Authorization": "Bearer " + os.environ["OPS_TOKEN"]},
        )
        items = {item["id"]: item for item in queue.json()["items"]}
        assert (
            items[review_id]["outcome"] == "rto" and not items[review_id]["uncertain"]
        )
        assert items[i]["outcome"] == "address" and items[i]["replied"]
        assert items[i]["status"] == "opted_out"
        assert items[i]["resolution_seconds"] >= 0
        assert not items[k]["replied"] and not items[k]["uncertain"]
        assert items[j]["status"] == "opted_out"
        assert "secret" not in items[i]
        monkeypatch.setenv("ENABLE_EVAL_HOOKS", "false")
        assert (
            await h.post(prefix, json={"awb": "x", "tms_api_key": key})
        ).status_code == 404
