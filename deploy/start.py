"""Adapt Render's generated environment for the async PostgreSQL pilot."""

import base64
import hashlib
import os
import subprocess
import sys


def configure() -> None:
    if "NEON_DATABASE_URL" in os.environ:
        from urllib.parse import urlsplit

        target = os.environ.pop("NEON_DATABASE_URL")
        if not (urlsplit(target).hostname or "").endswith(
            (".neon.tech", ".neon.build")
        ):
            raise ValueError("Invalid Neon endpoint")
        os.environ["DATABASE_URL"] = target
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
