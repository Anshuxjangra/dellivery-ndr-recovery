import asyncio

from alembic import context
from sqlalchemy import Connection

from app.db.repo import engine


def migrate(c: Connection) -> None:
    context.configure(connection=c)
    with context.begin_transaction():
        context.run_migrations()


async def run() -> None:
    async with engine.connect() as c:
        await c.run_sync(migrate)
    await engine.dispose()


asyncio.run(run())
