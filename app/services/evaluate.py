import json
import sys
from collections import Counter
from datetime import date

from app.domain.state_machine import Payload, decide


def run(path: str, cost: float) -> None:
    scores: Counter[str] = Counter()
    rescued = 0
    with open(path) as f:
        for line in f:
            x = json.loads(line)
            p: Payload = {}
            rejected = set()
            action = "no_reply"
            data: Payload = {}
            for raw in x["customer_turns"]:
                d = decide(raw, p, date(2026, 12, 21))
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
    run(sys.argv[1], float(sys.argv[2]))
