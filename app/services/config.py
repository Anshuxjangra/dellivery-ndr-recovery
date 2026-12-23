import json
import os
from dataclasses import dataclass

from app.domain.copy import LANG


@dataclass(frozen=True)
class Policy:
    languages: list[str]
    actions: list[str]
    greeting: str


def policy(brand: str) -> Policy:
    cfg = json.loads(os.getenv("BRANDS", "{}")).get(brand, {})
    return Policy(
        cfg.get("languages", LANG),
        cfg.get("actions", ["address", "reattempt", "payment-mode", "rto"]),
        cfg.get("greeting", ""),
    )
