"""Public guided examples. Only synthetic, predefined inputs reach these scenarios."""

from datetime import date

import httpx

from app.db.repo import Row
from app.domain.copy import opener, proposal, say
from app.domain.identity import write_key
from app.domain.state_machine import Payload
from app.integrations.tms.client import TMS
from app.services.understanding import understand

CASES = {
    "intent": (
        "COD_NOT_READY",
        "en",
        ["I prefer paying with my debit card", "Yes, please"],
    ),
    "retry": (
        "CUSTOMER_NOT_REACHABLE",
        "hinglish",
        ["Kal subah aa jaana", "Subah nahi, shaam ko bhej do", "Haan sahi hai"],
    ),
    "address": (
        "ADDRESS_ISSUE",
        "hi",
        ["Flat 8, Demo Lane, Park के पास, पिनकोड 11000", "110001", "हाँ, सही है"],
    ),
    "prepaid": ("COD_NOT_READY", "ta", ["ஆம்", "சரி"]),
    "stop": ("CUSTOMER_REFUSED", "en", ["Can I get a discount?", "STOP"]),
}


class FixtureTransport(TMS):
    """Only this in-memory request handler runs, including during verification."""

    def __init__(self, fault: str):
        super().__init__("fixture")
        self.state: Row = {"awb": "DEMO-01"}
        self.fault = fault
        self.reads = 0
        self.writes = 0

    async def request(
        self, path: str, d: Row | None = None, idem: str = ""
    ) -> httpx.Response | None:
        if d is not None:
            self.writes += 1
            match path.split("/")[-1]:
                case "reattempt":
                    self.state["next_attempt"] = d
                case "address":
                    self.state["address"] = d
                case "payment-mode":
                    self.state["payment_mode"] = "PREPAID_PENDING"
                case "opt-out":
                    self.state["opted_out"] = True
            if self.fault != "normal":
                return None
        else:
            self.reads += 1
            if self.fault == "blocked":
                return httpx.Response(403)
            if self.fault == "conflict":
                return httpx.Response(
                    200,
                    json={
                        "awb": "DEMO-01",
                        "next_attempt": dict(
                            self.state["next_attempt"], slot="morning"
                        ),
                    },
                )
        return httpx.Response(200, json=self.state)


async def walkthrough(case: str, fault: str = "saved") -> list[Row]:
    reason, language, messages = CASES[case]
    transport = FixtureTransport(fault if case == "retry" else "normal")
    frames: list[Row] = []

    def add(title: str, body: str = "", customer: bool = False) -> None:
        frames.append(
            {
                "title": title,
                "text": body,
                "customer": customer,
                "writes": transport.writes,
                "reads": transport.reads,
            }
        )

    add("First contact", opener(reason, language))
    pending: Payload = {}

    async def audit(name: str) -> None:
        if name == "tms_write_attempt":
            add("Send one confirmed request")
        if name == "tms_reconciled":
            add("Response lost · GET verified the saved slot")

    for index, message in enumerate(messages):
        add("Customer reply", message, True)
        d, source = await understand(
            message, pending, date(2026, 12, 21), reason if index == 0 else ""
        )
        if case == "intent" and index == 0:
            if source != "minilm_payment-mode":
                add(
                    "No confident match · no change requested",
                    say("redirect", language),
                )
                break
            add("MiniLM identified a prepaid request · no action yet")
        if d.execute:
            key = write_key("DEMO-01", d.kind, d.data)
            ok = await transport.write("DEMO-01", d.kind, d.data, key, audit)
            if not ok:
                if case != "retry" or fault not in ("blocked", "conflict"):
                    raise RuntimeError("Unexpected fixture state")
                add(
                    "GET found morning instead of evening"
                    if fault == "conflict"
                    else "Verification denied by TMS · HTTP 403"
                )
                add("Desk review · no second booking", say("human", language))
                break
            if d.kind == "opt-out":
                add("Opted out · all further contact blocked")
            else:
                add("Confirmed in simulated TMS", say("done_" + d.kind, language))
        elif d.kind in ("address", "reattempt", "payment-mode"):
            if d.kind == "address":
                d.data["city"] = "Delhi"
                add("Serviceable PIN · simulated lookup")
            pending = dict(d.data, action=d.kind)
            add("Awaiting explicit confirmation", proposal(d.kind, d.data, language))
        else:
            pending = d.data
            if d.kind == "details":
                add("Incomplete PIN · address retained", say("ask_pin", language))
            else:
                add("No financial promises", say(d.kind, language))
    return frames
