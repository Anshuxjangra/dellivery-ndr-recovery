import os
import secrets
from importlib import import_module

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import Connection, text
from sqlalchemy.ext.asyncio import create_async_engine

from app.db.transfer import copy_pilot


def schema(c: Connection) -> None:
    name = "rehearsal_" + secrets.token_hex(10)
    c.execute(text(f"CREATE SCHEMA {name}"))
    c.execute(text(f"SET LOCAL search_path TO {name}"))
    c.execute(text("CREATE TABLE alembic_version(version_num text)"))
    c.execute(text("INSERT INTO alembic_version VALUES ('001')"))
    with Operations.context(MigrationContext.configure(c)):
        import_module("app.db.migrations.versions.001").upgrade()


@pytest.mark.skipif(
    not os.getenv("TEST_DATABASE_URL"), reason="needs isolated PostgreSQL"
)
async def test_transfer():
    engine = create_async_engine(os.environ["TEST_DATABASE_URL"])
    try:
        async with engine.connect() as src, engine.connect() as dst:
            for db in (src, dst):
                await db.run_sync(schema)
            for sql in [
                "INSERT INTO threads(id,tenant,awb,secret,brand,reason,language,pending) VALUES('c','t','a','sealed','brand','reason','ta','opaque')",
                "INSERT INTO timeline_events(id,conversation_id,event,body) SELECT n,'c','inbound_received','sealed' FROM generate_series(1,205) n",
                "INSERT INTO tms_write_ledger(tenant,idempotency_key,conversation_id,action,payload,state) VALUES('t','key','c','address','opaque','PENDING')",
                "INSERT INTO quotas VALUES('t',ARRAY[0.25,0.75])",
            ]:
                await src.execute(text(sql))
            counts = await copy_pilot(src, dst)
            assert counts == {
                "threads": 1,
                "timeline_events": 205,
                "tms_write_ledger": 1,
                "quotas": 1,
            }
            assert (
                await dst.scalar(
                    text(
                        "INSERT INTO timeline_events(conversation_id,event) VALUES('c','human_takeover') RETURNING id"
                    )
                )
                == 206
            )
            with pytest.raises(RuntimeError, match="contains data"):
                await copy_pilot(src, dst)
            assert await src.scalar(text("SELECT count(*) FROM timeline_events")) == 205
    finally:
        await engine.dispose()
