import httpx
import pytest

from app.main import app


@pytest.mark.parametrize("case", ["retry", "address", "prepaid", "stop", "intent"])
async def test_isolated_walkthrough(case, respx_mock):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test", timeout=5
    ) as client:
        response = await client.get("/api/demo/" + case)
        assert response.status_code == 200
        frames = response.json()
        assert not respx_mock.calls
        assert frames[-1]["writes"] == 1
        assert not any(frame["writes"] for frame in frames if frame["customer"])
        if case == "intent":
            assert "MiniLM" in frames[2]["title"]
            assert frames[2]["writes"] == 0
        if case == "stop":
            assert frames[-1]["text"] == ""
        if case == "retry":
            assert "GET verified" in frames[-2]["title"]
            assert "shaam" in frames[4]["text"]
        assert (await client.get("/api/demo/other")).status_code == 422


@pytest.mark.parametrize(
    ("fault", "reads", "review"),
    [
        ("normal", 0, False),
        ("saved", 1, False),
        ("conflict", 1, True),
        ("blocked", 1, True),
    ],
)
async def test_simulated_courier_uses_real_retry_policy(
    fault, reads, review, respx_mock
):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test", timeout=5
    ) as h:
        frames = (await h.get("/api/demo/retry", params={"fault": fault})).json()
        assert frames[-1]["reads"] == reads
        assert frames[-1]["writes"] == 1
        assert ("Desk review" in frames[-1]["title"]) == review
        assert not respx_mock.calls
        assert (await h.get("/api/demo/retry?fault=unsupported")).status_code == 422
