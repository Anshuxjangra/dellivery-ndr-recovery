import asyncio
import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path

from app.domain.state_machine import Payload
from app.services.understanding import understand


async def run(path: str, cost: float) -> None:
    scores: Counter[str] = Counter()
    rescued = 0
    lines = await asyncio.to_thread(Path(path).read_text)
    for line in lines.splitlines():
        x = json.loads(line)
        p: Payload = {}
        rejected = set()
        action = "no_reply"
        data: Payload = {}
        for i, raw in enumerate(x["customer_turns"]):
            d, _ = await understand(
                raw, p, date(2026, 12, 21), x["reason_code"] if i == 0 else ""
            )
            action = d.kind
            data = d.data
            if action == "details":
                rejected.add(data.get("pincode"))
            if d.execute:
                action = {
                    "address": "address_update",
                    "payment-mode": "prepaid",
                    "opt-out": "opt_out",
                }.get(action, action)
                break
            if action in ("reattempt", "address", "payment-mode", "rto"):
                p = dict(data, action=action)
                action = "unconfirmed"
            else:
                p = data
        g = x["gold"]
        ok = action == g["action"]
        if action == "address_update":
            if g.get("must_reject_pincode"):
                ok &= str(g["must_reject_pincode"]) in rejected
            ok &= all(data[k] == g.get(k) for k in ("line1", "landmark", "pincode"))
        if action == "reattempt":
            ok &= data["slot"] == g.get("slot") and date.fromisoformat(
                data["date"]
            ).day == 21 + g.get("day_offset", 0)
        scores["correct" if ok else g["action"]] += 1
        rescued += int(ok and action in ("address_update", "reattempt", "prepaid"))
    print(
        dict(scores),
        scores["correct"] / scores.total(),
        rescued,
        "provisional rescues",
        cost / rescued if rescued else None,
        "INR each",
    )


if __name__ == "__main__":
    asyncio.run(run(sys.argv[1], float(sys.argv[2])))
