"""Adapt Render's generated environment for the async PostgreSQL pilot."""

import base64
import hashlib
import os
import subprocess
import sys


def configure() -> None:
    url = os.environ["DATABASE_URL"]
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            os.environ["DATABASE_URL"] = "postgresql+asyncpg://" + url[len(prefix) :]
            break
    seed = os.environ.pop("VAULT_SEED")
    os.environ["SECRET"] = base64.urlsafe_b64encode(
        hashlib.sha256(seed.encode()).digest()
    ).decode()


if __name__ == "__main__":
    configure()
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"], check=True, timeout=90
    )
    os.execv(
        sys.executable,
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "0.0.0.0",
            "--port",
            os.environ["PORT"],
            "--no-access-log",
        ],
    )
