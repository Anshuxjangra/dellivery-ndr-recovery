"""Offline transfer of the pilot schema after all source writers have stopped."""

import asyncio
import os

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine

from app.db.connection import connect_options, database_url

# Compare textual keys bytewise across clusters with different default locales.
TABLES = {
    "threads": 'id COLLATE "C"',
    "timeline_events": "id",
    "tms_write_ledger": 'tenant COLLATE "C",idempotency_key COLLATE "C"',
    "quotas": 'tenant COLLATE "C"',
}


async def copy_pilot(
    source: AsyncConnection, target: AsyncConnection
) -> dict[str, int]:
    """Requires transactions on both connections. Caller commits target on success."""
    for db in (source, target):
        await db.execute(text("SET LOCAL lock_timeout = '5s'"))
        await db.execute(text("SET LOCAL TIME ZONE 'UTC'"))
        if (
            await db.execute(text("SELECT version_num FROM alembic_version"))
        ).scalars().all() != ["001"]:
            raise RuntimeError("Expected pilot schema revision 001")
    names = ", ".join(TABLES)
    await source.execute(text(f"LOCK TABLE {names} IN SHARE MODE"))
    await target.execute(text(f"LOCK TABLE {names} IN EXCLUSIVE MODE"))
    for name in TABLES:
        if await target.scalar(text(f"SELECT EXISTS(SELECT 1 FROM {name})")):
            raise RuntimeError("Target contains data")
    counts = {}
    for name, order in TABLES.items():
        query = text(f"SELECT * FROM {name} ORDER BY {order}")
        columns = (await source.execute(text(f"SELECT * FROM {name} LIMIT 0"))).keys()
        if list(columns) != list(
            (await target.execute(text(f"SELECT * FROM {name} LIMIT 0"))).keys()
        ):
            raise RuntimeError("Schema mismatch")
        insert = text(
            f"INSERT INTO {name} ({','.join(columns)}) VALUES ({','.join(':' + k for k in columns)})"
        )
        counts[name] = 0
        async with source.stream(query) as stream:
            async for batch in stream.mappings().partitions(200):
                await target.execute(insert, [dict(row) for row in batch])
                counts[name] += len(batch)
        async with source.stream(query) as left, target.stream(query) as right:
            while True:
                a, b = await left.fetchmany(200), await right.fetchmany(200)
                if a != b:
                    raise RuntimeError("Row verification failed")
                if not a:
                    break
    next_id = await target.scalar(
        text("SELECT coalesce(max(id),0)+1 FROM timeline_events")
    )
    await target.execute(
        text(f"ALTER SEQUENCE timeline_events_id_seq RESTART WITH {int(next_id)}")
    )
    return counts


async def main() -> None:
    if os.environ.get("SOURCE_WRITERS_STOPPED") != "yes":
        raise RuntimeError("Stop source writers first")
    source = database_url(os.environ["DATABASE_URL"])
    target = database_url(os.environ["NEON_DATABASE_URL"])
    if (
        not (target.host or "").endswith((".neon.tech", ".neon.build"))
        or source == target
    ):
        raise ValueError("Expected a separate Neon target")
    old, new = [
        create_async_engine(
            url,
            hide_parameters=True,
            connect_args=connect_options(url, 90),
        )
        for url in (source, target)
    ]
    try:
        async with asyncio.timeout(600), old.begin() as src, new.begin() as dst:
            counts = await copy_pilot(src, dst)
        print("Verified rows", counts)
    finally:
        await old.dispose()
        await new.dispose()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as exc:  # noqa: BLE001 - never emit connection details or row data
        raise SystemExit(
            f"Transfer stopped ({type(exc).__name__}). Inspect the target before retrying."
        ) from None
