import asyncio
import os
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine

from app.domain.errors import Failure
from app.privacy.vault import reveal, seal

type Row = dict[str, Any]
engine = create_async_engine(
    os.environ["DATABASE_URL"],
    pool_size=12,
    max_overflow=8,
    pool_timeout=10,
    connect_args={"timeout": 8, "command_timeout": 15},
    hide_parameters=True,
)


async def rows(c: AsyncConnection, sql: str, **kw: Any) -> list[Row]:
    return [dict(x) for x in (await c.execute(text(sql), kw)).mappings()]


async def get(c: AsyncConnection, id: str, lock: bool = True) -> Row:
    r = await rows(
        c, "SELECT * FROM threads WHERE id=:id" + (" FOR UPDATE" if lock else ""), id=id
    )
    if not r:
        raise Failure(404)
    return r[0]


async def event(
    c: AsyncConnection, id: str, name: str, body: str | None = None
) -> None:
    await c.execute(
        text(
            "INSERT INTO timeline_events(conversation_id,event,body) VALUES(:id,:e,:b)"
        ),
        {"id": id, "e": name, "b": seal(body) if body else None},
    )


async def update(
    c: AsyncConnection,
    id: str,
    status: str,
    p: Row | None = None,
    outcome: str | None = None,
) -> None:
    await c.execute(
        text(
            "UPDATE threads SET status=:s,pending=:p,updated=now(),outcome=COALESCE(:o,outcome),resolved=CASE WHEN :s='resolved' THEN now() ELSE resolved END WHERE id=:id"
        ),
        {"id": id, "s": status, "p": seal(p) if p else None, "o": outcome},
    )


async def reserve(tenant: str) -> None:
    for _ in range(90):
        async with engine.begin() as c:
            await c.execute(
                text("INSERT INTO quotas(tenant) VALUES(:t) ON CONFLICT DO NOTHING"),
                {"t": tenant},
            )
            q = (
                await rows(
                    c, "SELECT hits FROM quotas WHERE tenant=:t FOR UPDATE", t=tenant
                )
            )[0]
            now = float(
                await c.scalar(text("SELECT extract(epoch from clock_timestamp())"))
            )
            hits = [v for v in q["hits"] if v > now - 61]
            if len(hits) < 24:
                await c.execute(
                    text("UPDATE quotas SET hits=:h WHERE tenant=:t"),
                    {"h": hits + [now], "t": tenant},
                )
                return
        await asyncio.sleep(max(0.05, hits[0] + 61 - now))
    raise Failure()


async def history(c: AsyncConnection, id: str) -> list[Row]:
    items = await rows(
        c,
        "SELECT event,body,at FROM timeline_events WHERE conversation_id=:id ORDER BY id",
        id=id,
    )
    for i in items:
        if i["body"]:
            i["body"] = reveal(i["body"])
    return items
