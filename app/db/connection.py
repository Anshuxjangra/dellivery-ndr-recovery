"""One direct PostgreSQL connection policy for Alembic, locks and application data."""

import os
import ssl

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


def connect_options(url: URL, command_timeout: int) -> dict[str, object]:
    options: dict[str, object] = {"timeout": 15, "command_timeout": command_timeout}
    if url.query.get("ssl") == "verify-full":
        # asyncpg's verify-full string looks for ~/.postgresql/root.crt.
        # Use the platform CA store with certificate and hostname verification.
        options["ssl"] = ssl.create_default_context()
    return options


def database_engine(*, locks: bool = False) -> AsyncEngine:
    url = database_url(os.environ["DATABASE_URL"])
    return create_async_engine(
        url,
        pool_size=6 if locks else 12,
        max_overflow=0 if locks else 8,
        pool_timeout=90 if locks else 10,
        pool_pre_ping=True,
        connect_args=connect_options(url, 120 if locks else 15),
        hide_parameters=True,
    )
