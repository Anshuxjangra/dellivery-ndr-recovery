import httpx
import pytest

from app.main import app


@pytest.mark.parametrize(
    "reason,turns,outcome",
    [
        (
            "COD_NOT_READY",
            ["I prefer paying with my debit card", "yes"],
            "payment-mode",
        ),
        (
            "ADDRESS_ISSUE",
            ["Flat 2, Demo Road, near Park, 110001", "110016", "हाँ"],
            "address",
        ),
        ("CUSTOMER_REFUSED", ["send it back", "yes"], "rto"),
        ("CUSTOMER_NOT_REACHABLE", ["STOP"], "opt-out"),
    ],
)
async def test_preview_isolated(reason, turns, outcome, respx_mock):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test", timeout=10
    ) as h:
        result = (await h.post("/api/preview", json={"reason": reason})).json()
        assert result["status"] == "waiting"
        for turn in turns:
            assert result["outcome"] is None
            result = (
                await h.post(
                    "/api/preview", json={"cursor": result["cursor"], "text": turn}
                )
            ).json()
        assert result["outcome"] == outcome and not respx_mock.calls
        assert (
            await h.post(
                "/api/preview", json={"cursor": result["cursor"], "text": "yes"}
            )
        ).status_code == 409
        assert (
            await h.post("/api/preview", json={"cursor": "wrong", "text": "yes"})
        ).status_code == 422
        assert (
            await h.post("/api/preview", json={"tms_api_key": "invalid"})
        ).status_code == 422
