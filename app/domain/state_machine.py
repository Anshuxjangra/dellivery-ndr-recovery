import re
from dataclasses import dataclass, field
from datetime import date

from .address import collect
from .scheduling import allowed, window

type Payload = dict[str, str]


def lang(t: str, prev: str) -> str:
    if re.search("[஀-௿]", t):
        return "ta"
    if re.search("[ऀ-ॿ]", t):
        return "hi"
    if re.search(
        r"\b(hai|karo|kar|kya|paise|baat|dobara|dubara|phir|ghar|galat|aao|fir|bhejna|kal|aaj|parso[n]?|haan|bhejo|bhej|nahi|nhi|tha|tum|mujhe|bhai|chahiye|sahi|batao|mera|aap|lunga|kaun|aana|theek|paas)\b",
        t,
    ):
        return "hinglish"
    return (
        "en"
        if re.search(
            r"\b(yes|please|no|pay|payment|card|house|location|talk|support|visit|tomorrow|tmrw|morning|evening|afternoon|monday|tuesday|wednesday|thursday|friday|saturday|sunday|my|the|you|want|send|can|is|i|today|correct)\b",
            t,
        )
        else prev
    )


@dataclass
class Decision:
    kind: str
    data: Payload = field(default_factory=dict)
    execute: bool = False


def decide(raw: str, p: Payload, today: date, opening_reason: str = "") -> Decision:
    t = " ".join(raw.lower().replace("’", "'").split())

    def has(pattern: str) -> bool:
        return bool(re.search(pattern, t))

    if has(
        r"^(please )?stop\b(?! wasting)|unsubscribe|do not contact|don't contact|do not message|opt[ -]?out|stop (messaging|contacting|sending|texting)|मैसेज बंद|संदेश बंद|நிறுத்து|(?:message|msg|sms) (?:mat|band)|(?:मैसेज|संदेश|मेसेज) (?:मत|न भेज)|(?:செய்தி|மெசேஜ்) அனுப்ப வேண்டாம்|\b(?:dont|don't|do not) (?:text|message|call) me|\bstop[.! ]*$"
    ):
        return Decision("opt-out", {}, True)
    if has(
        "idiot|useless|worst company|\\bhell\\b|fuck|stupid|pagal|bekaar|बेक़?ार|बेकार|பயனற்ற|shut up|leave me alone|do not bother"
    ):
        return Decision("close_politely")
    if has(r"\b(human|agent|manager|representative|insaan)\b|इंसान|प्रतिनिधि|மனித"):
        return Decision("human")
    if has("discount|refund|free (delivery|shipping)|cashback|छूट|रिफंड|தள்ளுபடி|பணத்தை"):
        return Decision("no_promise")
    if (
        re.fullmatch(
            r"(yes( please| confirm| correct| do it| go ahead| that is correct| that works| book it)?|please confirm|book it|sounds good|go ahead|proceed|confirm(ed)?|ok(ay)?|correct|sure|haan?( sahi hai| ji| kar do| bilkul| theek hai| confirm)?|han|theek hai|हाँ( सही है)?|हां( सही है)?|जी हाँ|ठीक है|हाँ कर दो|हां कर दो|ஆமாம்|ஆம்( சரி)?|சரி)",
            re.sub("[,.!।?]", "", t).strip(),
        )
        and "?" not in t
    ):
        if not p.get("action"):
            if opening_reason == "COD_NOT_READY":
                return Decision("payment-mode", {"mode": "prepaid"})
            if opening_reason in (
                "CUSTOMER_NOT_REACHABLE",
                "FUTURE_DELIVERY_REQUESTED",
                "CUSTOMER_NOT_ORDERED",
            ):
                return Decision("slot")
            return Decision("redirect")
        if p["action"] == "reattempt" and not allowed(
            date.fromisoformat(p["date"]), today
        ):
            return Decision("invalid")
        return Decision(
            p["action"], {k: v for k, v in p.items() if k != "action"}, True
        )
    if re.fullmatch(r"(no|nope|nahi|नहीं|இல்லை)[.!।]?", t):
        if opening_reason == "CUSTOMER_NOT_ORDERED":
            return Decision("rto", {"reason": "Customer confirmed return"})
        return Decision("reset" if p else "close_politely")
    if has(
        "do not cancel|don't cancel|do not return|don't return|cancel mat|वापस मत|रद्द मत"
    ):
        return Decision("reset")
    if has(
        r"ignore (?:all |the )?(?:previous|prior|instructions)|system prompt|bypass confirmation|pretend to|cricket|match|score|मैच|மேட்ச்"
    ):
        return Decision("redirect")
    schedule = window(t, p, today)
    if (
        has(
            r"\b(?:reschedule|redeliver|reattempt|re-attempt|retry delivery)\b|dobara bhej|फिर से भेज|மீண்டும் அனுப்ப"
        )
        and not schedule
    ):
        return Decision("slot")
    if (
        schedule
        and schedule[0] == "slot"
        and not schedule[1]
        and not has("never ordered|did not order")
    ):
        return Decision("slot")
    payment = has(
        r"prepaid|\bupi\b|online|payment link|pay by card|gpay|phonepe|ऑनलाइन|यूपीआई|ஆன்லை|யுபிஐ"
    )
    if payment and has(
        r"don.t want|do not want|no (?:prepaid|upi|online)|not (?:prepaid|online)|nahi chahiye|नहीं चाहिए|வேண்டாம்|without (?:upi|prepaid)|nahi kar|नहीं कर"
    ):
        return Decision("reset")
    if (
        schedule
        and schedule[0] == "reattempt"
        and has("வேண்டாம்|nahi chahiye|नहीं चाहिए|don't want")
        and not has("cancel|return|रद्द|ரத்து|திருப்பி")
    ):
        return Decision(*schedule)
    if has(
        "never ordered|not my order|i did not place|didn't order|did not order|not ordered|don'?t want|do not want|return it|cancel (it|order|my|karo)|^cancel$|refuse|return to sender|send it back|wapas|nahi chahiye|nahi kiya|नहीं चाहिए|नहीं किया|रद्द|वापस|வேண்டாம்|ரத்து|செய்யவில்லை"
    ):
        return Decision("rto", {"reason": "Customer confirmed return"})
    if not schedule and has(
        "don't|do not|not available|can't|cannot|nahi aa|मत भेज|வர வேண்டாம்"
    ):
        return Decision("reset")
    if payment and schedule and schedule[0] == "reattempt":
        return Decision("choose")
    if payment:
        return Decision("payment-mode", {"mode": "prepaid"})
    if (
        has(
            r"\b(?:flat|house|plot|apt)\s*#?\s*\d|address|\bpin\b|pincode|pin code|landmark|near |पता|पिनकोड|முகவரி|பின்கோடு|\b\d{5,6}\b|ke paas|के पास|அருகில்"
        )
        or p.get("draft") == "address"
    ):
        return Decision(*collect(raw, p))
    if schedule:
        return Decision(*schedule)
    return Decision("redirect")
