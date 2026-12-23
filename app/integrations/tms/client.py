import asyncio
import random
from collections.abc import AsyncIterator, Awaitable, Callable

import httpx

from app.db.repo import Row, reserve
from app.domain.errors import Failure
from app.privacy.vault import digest, log

BASE = "https://d2fx6o52qv8n2b.cloudfront.net/v1/"


def matches(s: Row, a: str, d: Row) -> bool:
    match a:
        case "reattempt":
            return all(
                (s.get("next_attempt") or {}).get(k) == d[k] for k in ("date", "slot")
            )
        case "address":
            return all((s.get("address") or {}).get(k) == v for k, v in d.items())
        case "payment-mode":
            return s.get("payment_mode") in ("PREPAID_PENDING", "PREPAID")
        case "opt-out":
            return s.get("opted_out") is True
        case "rto":
            return s.get("status") == "RTO_CONFIRMED"
    return False


async def pause(i: int, r: httpx.Response | None) -> None:
    wait = r.headers.get("retry-after", "0") if r is not None else "0"
    await asyncio.sleep(
        max(float(wait) if wait.isdigit() else 0, random.uniform(0.25, 0.6) * 2**i)
    )


class TMS:
    def __init__(self, key: str, limit: Callable[[str], Awaitable[None]] = reserve):
        self.tenant = digest(key)
        self.headers = {"Authorization": "Bearer " + key}
        self.limit = limit

    async def request(
        self, path: str, d: Row | None = None, idem: str = ""
    ) -> httpx.Response | None:
        await self.limit(self.tenant)
        async with httpx.AsyncClient(
            base_url=BASE,
            headers=self.headers,
            timeout=httpx.Timeout(10, connect=4),
            trust_env=False,
        ) as h:
            try:
                if d is None:
                    return await h.get(path)
                return await h.post(path, json=d, headers={"Idempotency-Key": idem})
            except httpx.TransportError:
                return None

    async def read(self, path: str) -> Row:
        for i in range(4):
            r = await self.request(path)
            if r is not None:
                if r.is_success:
                    try:
                        return dict(r.json())
                    except (TypeError, ValueError):
                        pass
                elif r.status_code < 500 and r.status_code != 429:
                    raise Failure(r.status_code)
            log.info("retry")
            if i < 3:
                await pause(i, r)
        raise Failure()

    async def feed(self, awb: str = "") -> AsyncIterator[Row]:
        page = 1
        while True:
            result = await self.read(
                f"ndr?page={page}&per_page=50&"
                + ("awb=" + awb if awb else "status=open")
            )
            for row in result["data"]:
                if not awb or row["awb"] == awb:
                    yield row
            n = result["next_page"]
            if n is None:
                return
            if not isinstance(n, int) or n <= page:
                raise Failure()
            page = n

    async def write(
        self,
        awb: str,
        a: str,
        d: Row,
        idem: str,
        audit: Callable[[str], Awaitable[None]],
        recover: bool = False,
    ) -> bool:
        path = "shipments/" + awb
        for i in range(4):
            if recover:
                try:
                    s = await self.read(path)
                except Failure:
                    return False
                if s.get("awb", awb) != awb:
                    await audit("tms_verification_mismatch")
                    return False
                if matches(s, a, d):
                    await audit("tms_reconciled")
                    return True
                await audit("tms_verification_mismatch")
                # A dispatcher may already have chosen a different slot or return.
                if s.get("opted_out") or (
                    a != "opt-out"
                    and (
                        s.get("status") in ("RTO_CONFIRMED", "DELIVERED")
                        or (a == "reattempt" and s.get("next_attempt"))
                    )
                ):
                    return False
            if i == 3:
                return False
            await audit("tms_write_attempt")
            r = await self.request(path + "/" + a, d, idem)
            if r is not None and r.is_success:
                try:
                    body = r.json()
                    if body.get("awb", awb) == awb and matches(body, a, d):
                        return True
                except (ValueError, AttributeError):
                    pass
            if (
                r is not None
                and 400 <= r.status_code < 500
                and r.status_code not in (408, 429)
            ):
                return False
            recover = r is None or r.status_code != 429
            if i < 3:
                await pause(i, r)
        return False
