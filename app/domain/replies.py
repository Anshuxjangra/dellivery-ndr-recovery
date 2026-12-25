"""The desk and the interactive sandbox share one confirmation and wording policy."""

from dataclasses import dataclass

from .address import missing
from .copy import proposal, say
from .state_machine import Decision, Payload


@dataclass(frozen=True)
class ResponsePlan:
    status: str
    pending: Payload
    message: str


def plan(d: Decision, language: str) -> ResponsePlan:
    if d.execute:
        raise ValueError("Mutations must first be reconciled")
    k = d.kind
    if k in ("address", "payment-mode", "reattempt", "rto"):
        return ResponsePlan(
            "confirming", dict(d.data, action=k), proposal(k, d.data, language)
        )
    status = {"human": "human", "close_politely": "closed"}.get(k, "active")
    if k == "details":
        k = missing(d.data)
    if k == "slot" and d.data:
        k = "ask_time" if "date" in d.data else "ask_day"
    msg = say("redirect" if k == "reset" else k, language)
    if k == "invalid":
        msg += " " + say("slot", language)
    return ResponsePlan(status, d.data, msg)
