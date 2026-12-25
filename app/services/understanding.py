"""A local encoder can suggest a next question, never authorize a mutation."""

import asyncio
import os
import re
from datetime import date
from functools import lru_cache
from typing import TYPE_CHECKING

from app.domain.state_machine import Decision, Payload, decide
from app.privacy.features import features

if TYPE_CHECKING:
    from app.integrations.intent.model import Encoder, Prediction

# Each suggestion requires both semantic agreement and evidence of its subject.
EVIDENCE = {
    "slot": r"\b(visit|again|come|attempt|time|day|later|courier|away|phir|fir|dubara|baad|aana|bhejna|aao)\b|समय|दिन|आइए|आना|வர|நேர|நாள்",
    "address": r"\b(house|building|door|street|location|moved|shift|ghar|makan)\b|मकान|जगह|गली|घर|வீ|இடத்த",
    "human": r"\b(support|supervisor|talk|speak|care|baat|person|someone)\b|बात|सेवा|अधिकारी|பேச|சேவை",
    "payment-mode": r"\b(pay|payment|card|cashless|digitally|paise|transfer|link|paying)\b|भुगतान|पैसे|कार्ड|लिंक|பணம்|இணைப்பு|கார்டு",
    "rto": r"\b(cancel|take .+ back|no longer need|nobody .+ placed|wapis)\b|ले जाइए|எடுத்துச் செல்ல",
}


@lru_cache(maxsize=1)
def encoder() -> "Encoder|None":
    if os.getenv("ENABLE_INTENT_MODEL", "true").lower() != "true":
        return None
    try:
        from app.integrations.intent.model import Encoder

        return Encoder()
    except Exception:  # noqa: BLE001 - the deterministic policy must still operate
        return None


def suggest(t: str, pred: "Prediction") -> Decision | None:
    kind = pred.kind
    if kind not in EVIDENCE or not (pred.similarity >= 0.70 and pred.margin >= 0.09):
        return None
    if not re.search(EVIDENCE[kind], t):
        return None
    # Vocabulary filtering can discard a negation. Check the original clause
    # before allowing any inferred return or prepaid proposal.
    if kind in {"rto", "payment-mode"} and re.search(
        r"\b(no|not|never|cannot|can.t|don.t|dont|avoid|decline|nahi|nhi|mat|paid)\b|नहीं|मत |இல்லை|வேண்டாம்",
        t,
    ):
        return None
    if kind == "payment-mode":
        if re.search(r"\bcash\b", t):
            return None
        return Decision(kind, {"mode": "prepaid"})
    if kind == "rto":
        if pred.similarity < 0.82 or pred.margin < 0.15:
            return None
        return Decision(kind, {"reason": "Customer confirmed return"})
    if kind == "address":
        return Decision("details", {"draft": "address"})
    return Decision(kind)


async def understand(
    raw: str,
    p: Payload,
    today: date,
    opening_reason: str = "",
    *,
    use_model: bool = True,
) -> tuple[Decision, str | None]:
    baseline = decide(raw, p, today, opening_reason)
    if not use_model or baseline.kind != "redirect" or p or baseline.execute:
        return baseline, None
    try:
        async with asyncio.timeout(0.75):
            model = await asyncio.to_thread(encoder)
            if model is None:
                return baseline, None
            ids = features(raw, model.vocab)
            if not ids:
                return baseline, None
            prediction = await asyncio.to_thread(model.predict, ids)
            proposal = suggest(raw.casefold(), prediction)
            if proposal:
                return proposal, "minilm_" + proposal.kind
            return baseline, "minilm_abstained"
    except Exception:  # noqa: BLE001 - fail closed, without logging message contents
        return baseline, "minilm_fallback"
