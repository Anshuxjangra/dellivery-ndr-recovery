import argparse
import asyncio
import json
import math
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from app.domain.copy import LANG
from app.domain.state_machine import Payload
from app.services.understanding import understand

REFERENCE_DAY = date(2026, 12, 21)
OUTCOMES = {
    "address_update",
    "reattempt",
    "prepaid",
    "rto",
    "no_reply",
    "close_politely",
    "redirect",
    "no_promise",
    "opt_out",
    "human",
    "unconfirmed",
}


def breakdown(groups: dict[str, Counter[str]]) -> dict[str, dict[str, int]]:
    return {
        k: {"correct": v["correct"], "total": v.total()}
        for k, v in sorted(groups.items())
    }


async def run(path: str, cost: float) -> dict[str, object]:
    if not math.isfinite(cost) or cost < 0:
        raise ValueError("Spend must be finite and nonnegative")
    scores: Counter[str] = Counter()
    languages: dict[str, Counter[str]] = {}
    outcomes: dict[str, Counter[str]] = {}
    wrong_mutations = 0
    rescued = 0
    lines = await asyncio.to_thread(Path(path).read_text)
    for line in lines.splitlines():
        if not line.strip():
            continue
        x = json.loads(line)
        p: Payload = {}
        rejected = set()
        executed = False
        action = "no_reply"
        data: Payload = {}
        for i, raw in enumerate(x["customer_turns"]):
            d, _ = await understand(
                raw, p, REFERENCE_DAY, x["reason_code"] if i == 0 else ""
            )
            action = d.kind
            data = d.data
            if action == "details":
                rejected.add(data.get("pincode"))
            if d.execute:
                executed = True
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
        if ok and action == "address_update":
            if g.get("must_reject_pincode"):
                ok &= str(g["must_reject_pincode"]) in rejected
            ok &= all(data[k] == g.get(k) for k in ("line1", "landmark", "pincode"))
        if ok and action == "reattempt":
            ok &= data["slot"] == g.get("slot") and date.fromisoformat(
                data["date"]
            ) == REFERENCE_DAY + timedelta(days=g.get("day_offset", 0))
        # Never include arbitrary input strings or shipment identifiers in reports.
        language = x.get("language")
        expected = g["action"]
        bucket = "correct" if ok else "incorrect"
        scores[bucket] += 1
        languages.setdefault(language if language in LANG else "other", Counter())[
            bucket
        ] += 1
        outcomes.setdefault(expected if expected in OUTCOMES else "other", Counter())[
            bucket
        ] += 1
        wrong_mutations += int(executed and not ok)
        rescued += int(ok and action in ("address_update", "reattempt", "prepaid"))
    if not scores.total():
        raise ValueError("No conversations to evaluate")
    return {
        "total": scores.total(),
        "correct": scores["correct"],
        "accuracy": scores["correct"] / scores.total(),
        "incorrect_execution_decisions": wrong_mutations,
        "by_language": breakdown(languages),
        "by_expected_outcome": breakdown(outcomes),
        "provisional_rescues": rescued,
        "total_spend_inr": cost,
        "cost_per_recovery_action_inr": round(cost / rescued, 2) if rescued else None,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Replay supplied JSONL offline and print aggregate scores."
    )
    parser.add_argument("path")
    parser.add_argument("cost", type=float, help="Total spend in INR")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Fail if any outcome differs from the expected result",
    )
    args = parser.parse_args()
    report = asyncio.run(run(args.path, args.cost))
    print(json.dumps(report, indent=2, allow_nan=False))
    if args.strict and report["correct"] != report["total"]:
        raise SystemExit(1)
