"""Treat every free-text turn as private, including unfamiliar address formats."""

import re
from dataclasses import dataclass

from app.privacy.vault import reveal, seal

PII = re.compile(
    r"(?P<EMAIL>[^\s@]+@[^\s@]+)|(?P<PHONE>(?<!\d)(?:\+?91[ -]?)?[6-9](?:[ -]?\d){9}(?!\d))|(?P<PIN>(?<!\d)\d{6}(?!\d))"
)


@dataclass(frozen=True)
class Masked:
    display: str
    vault: str

    def restore(self) -> str:
        return "".join(reveal(self.vault))


def mask(raw: str) -> Masked:
    parts: list[str] = []
    tags: list[str] = []

    def add(label: str, value: str) -> None:
        if value:
            parts.append(value)
            tags.append(f"<{label}_{len(parts)}>")

    pos = 0
    for m in PII.finditer(raw):
        add("PRIVATE", raw[pos : m.start()])
        add(m.lastgroup or "PRIVATE", m[0])
        pos = m.end()
    add("PRIVATE", raw[pos:])
    return Masked("".join(tags), seal(parts))
