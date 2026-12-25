"""Small reproducible comparison, independent of the client pilot files."""

import asyncio
from collections import Counter
from datetime import date
from pathlib import Path

from app.services.understanding import understand


async def score() -> None:
    results: Counter[str] = Counter()
    for n, row in enumerate(
        Path(__file__).with_name("challenge.tsv").read_text().splitlines(), 1
    ):
        expected, language, text = row.split("\t")
        a, _ = await understand(text, {}, date(2026, 12, 21), use_model=False)
        b, source = await understand(text, {}, date(2026, 12, 21))
        results["total"] += 1
        results["rules_correct"] += a.kind == expected
        results["hybrid_correct"] += b.kind == expected
        results["regressions"] += a.kind == expected and b.kind != expected
        results["unexpected_executions"] += b.execute and not a.execute
        if b.kind != expected:
            print(n, language, expected, b.kind, source)
    print(dict(results))


if __name__ == "__main__":
    asyncio.run(score())
