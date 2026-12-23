import asyncio
import os
from collections.abc import Awaitable, Callable

from sqlalchemy import text

from app.db.repo import engine, get, rows
from app.domain.copy import say
from app.integrations.tms.client import TMS
from app.privacy.vault import log

from .orchestrator import handoff, recover_one, reply, serial, start


async def sweep() -> None:
    async with engine.begin() as c:
        pending = await rows(
            c,
            "SELECT DISTINCT conversation_id FROM tms_write_ledger WHERE state='PENDING' AND updated<now()-interval '2 minutes'",
        )
        due = await rows(
            c,
            "SELECT id FROM threads WHERE status='waiting' AND updated<now()-interval '30 minutes'",
        )
    for w in pending:
        await recover_one(w["conversation_id"])
    for item in due:
        id = item["id"]
        async with serial(id), engine.begin() as c:
            r = await get(c, id)
            if r["status"] != "waiting" or not await c.scalar(
                text(
                    "SELECT updated<now()-interval '30 minutes' FROM threads WHERE id=:i"
                ),
                {"i": id},
            ):
                continue
            if r["reminder_sent"]:
                await handoff(c, id)
            else:
                await c.execute(
                    text(
                        "UPDATE threads SET reminder_sent=true,updated=now() WHERE id=:i"
                    ),
                    {"i": id},
                )
                await reply(c, id, say("reminder", r["language"]))


async def poll() -> None:
    key = os.environ["TMS_KEY"]
    t = TMS(key)
    async for n in t.feed():
        n["_poll"] = True
        await start(t, key, n["awb"], n)


async def loop(fn: Callable[[], Awaitable[None]], seconds: int) -> None:
    while True:
        try:
            await fn()
        except Exception:  # noqa: BLE001 - prevent sensitive exception details at the process boundary
            log.error("worker_error")
        await asyncio.sleep(seconds)
