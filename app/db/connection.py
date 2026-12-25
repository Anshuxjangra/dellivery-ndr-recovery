"""One direct PostgreSQL connection policy for Alembic, locks and application data."""

import os

from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine


def database_url(raw: str) -> URL:
    url = make_url(raw)
    if url.drivername not in {"postgres", "postgresql", "postgresql+asyncpg"}:
        raise ValueError("Expected a PostgreSQL URL")
    url = url.set(drivername="postgresql+asyncpg")
    host = (url.host or "").lower()
    if host.endswith((".neon.tech", ".neon.build")):
        if "-pooler." in host:
            raise ValueError("Use the direct Neon endpoint with pooling disabled")
        if url.query.get("channel_binding") == "require":
            raise ValueError(
                "asyncpg cannot enforce channel binding. Use a direct verify-full URL."
            )
        if set(url.query) - {"sslmode", "ssl", "channel_binding"}:
            raise ValueError("Use a direct Neon URL with sslmode=verify-full")
        return url.set(query={"ssl": "verify-full"})
    return url


def database_engine(*, locks: bool = False) -> AsyncEngine:
    return create_async_engine(
        database_url(os.environ["DATABASE_URL"]),
        pool_size=6 if locks else 12,
        max_overflow=0 if locks else 8,
        pool_timeout=90 if locks else 10,
        pool_pre_ping=True,
        connect_args={"timeout": 15, "command_timeout": 120 if locks else 15},
        hide_parameters=True,
    )
