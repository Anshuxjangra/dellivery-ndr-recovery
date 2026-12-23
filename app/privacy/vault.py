import hashlib
import json
import logging
import os
from collections.abc import MutableMapping
from typing import Any

import structlog
from cryptography.fernet import Fernet

cipher = Fernet(os.environ["SECRET"])


def seal(value: object) -> str:
    return cipher.encrypt(json.dumps(value, ensure_ascii=False).encode()).decode()


def reveal(token: str) -> Any:
    return json.loads(cipher.decrypt(token.encode()))


def digest(*parts: object) -> str:
    return hashlib.sha256(
        json.dumps(parts, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def sanitize(
    logger: object, method: str, event: MutableMapping[str, Any]
) -> dict[str, Any]:
    return {
        "event": event["event"]
        if event.get("event") in ("request", "worker_error", "internal_error", "retry")
        else "redacted",
        "status": event.get("status") if isinstance(event.get("status"), int) else None,
    }


logging.disable(logging.CRITICAL)
structlog.configure(
    processors=[
        sanitize,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.JSONRenderer(),
    ],
    logger_factory=structlog.PrintLoggerFactory(),
)
log = structlog.get_logger()
