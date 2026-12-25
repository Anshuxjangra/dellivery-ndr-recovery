"""Stateless practice conversations. No database, operator token or TMS client."""

from datetime import datetime
from zoneinfo import ZoneInfo

from cryptography.fernet import InvalidToken

from app.domain.copy import opener, say
from app.domain.errors import Failure
from app.domain.replies import plan
from app.domain.state_machine import Decision, Payload, lang
from app.privacy.vault import reveal, seal
from app.services.understanding import understand


async def practice(
    reason: str, language: str, cursor: str | None, text: str | None
) -> dict[str, object]:
    state = "waiting"
    pending: Payload = {}
    events = []
    outcome = None
    if cursor:
        try:
            session = reveal(cursor)
        except (InvalidToken, ValueError):
            raise Failure(422) from None
        if (
            not isinstance(session, dict)
            or session.get("scope") != "practice"
            or not text
        ):
            raise Failure(422)
        reason, language, state, pending = (
            session[k] for k in ("reason", "language", "state", "pending")
        )
        if state not in {"waiting", "active", "confirming"}:
            raise Failure(409)
        d, source = await understand(
            text,
            pending,
            datetime.now(ZoneInfo("Asia/Kolkata")).date(),
            reason if state == "waiting" else "",
        )
        language = lang(text.lower(), language)
        events.append("pii_masked")
        if source:
            events.append(source)
        if d.execute:
            events.append("simulation_confirmed")
            outcome = d.kind
            pending = {}
            state = "opted_out" if outcome == "opt-out" else "resolved"
            msg = "" if state == "opted_out" else say("done_" + outcome, language)
        else:
            if d.kind == "address":
                events.append("simulated_pin_check")
                if d.data["pincode"] == "110016":
                    d.data["city"] = "Delhi"
                else:
                    d = Decision("unserved", dict(d.data, draft="address", pincode=""))
            response = plan(d, language)
            state, pending, msg = response.status, response.pending, response.message
            if state == "human":
                events.append("human_takeover")
    else:
        if text:
            raise Failure(422)
        events.append("ndr_ingested")
        msg = opener(reason, language)
    signed = seal(
        {
            "scope": "practice",
            "reason": reason,
            "language": language,
            "state": state,
            "pending": pending,
        }
    )
    return {
        "cursor": signed,
        "status": state,
        "language": language,
        "events": events,
        "message": msg,
        "outcome": outcome,
    }
