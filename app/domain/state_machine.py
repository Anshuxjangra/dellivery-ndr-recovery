import re
from dataclasses import dataclass, field
from datetime import date

from .scheduling import allowed, window

type Payload = dict[str, str]


def lang(t: str, prev: str) -> str:
    if re.search("[஀-௿]", t):
        return "ta"
    if re.search("[ऀ-ॿ]", t):
        return "hi"
    if re.search(
        r"\b(hai|karo|kar|kya|kal|aaj|parso[n]?|haan|bhejo|bhej|nahi|nhi|tha|tum|mujhe|bhai|chahiye|sahi|batao|mera|aap|lunga|kaun|aana|theek|paas)\b",
        t,
    ):
        return "hinglish"
    return (
        "en"
        if re.search(
            r"\b(yes|please|no|tomorrow|tmrw|morning|evening|afternoon|monday|tuesday|wednesday|thursday|friday|saturday|sunday|my|the|you|want|send|can|is|i|today|correct)\b",
            t,
        )
        else prev
    )


@dataclass
class Decision:
    kind: str
    data: Payload = field(default_factory=dict)
    execute: bool = False


def decide(raw: str, p: Payload, today: date) -> Decision:
    t = " ".join(raw.lower().replace("’", "'").split())

    def has(pattern: str) -> bool:
        return bool(re.search(pattern, t))

    if has(
        r"^(please )?stop\b(?! wasting)|unsubscribe|do not contact|don't contact|do not message|opt[ -]?out|stop (messaging|contacting|sending|texting)|मैसेज बंद|संदेश बंद|நிறுத்து|(?:message|msg|sms) (?:mat|band)|(?:मैसेज|संदेश|मेसेज) (?:मत|न भेज)|(?:செய்தி|மெசேஜ்) அனுப்ப வேண்டாம்|\b(?:dont|don't|do not) (?:text|message|call) me|\bstop[.! ]*$"
    ):
        return Decision("opt-out", {}, True)
    if has(
        "idiot|useless|worst company|hell\\b|fuck|stupid|pagal|bekaar|बेक़?ार|बेकार|பயனற்ற|shut up|leave me alone|do not bother"
    ):
        return Decision("close_politely")
    if has(r"\b(human|agent|manager|representative|insaan)\b|इंसान|प्रतिनिधि|மனித"):
        return Decision("human")
    if has("discount|refund|free delivery|छूट|रिफंड|தள்ளுபடி|பணத்தை"):
        return Decision("no_promise")
    if (
        p.get("action")
        and re.fullmatch(
            r"(yes( please| confirm| correct| do it| go ahead)?|go ahead|proceed|confirm(ed)?|ok(ay)?|correct|sure|haan?( sahi hai| ji| kar do| bilkul)?|han|theek hai|हाँ( सही है)?|हां( सही है)?|जी हाँ|ஆம்( சரி)?|சரி)",
            re.sub("[,.!।?]", "", t).strip(),
        )
        and "?" not in t
    ):
        if p["action"] == "reattempt" and not allowed(
            date.fromisoformat(p["date"]), today
        ):
            return Decision("invalid")
        return Decision(
            p["action"], {k: v for k, v in p.items() if k != "action"}, True
        )
    if re.fullmatch(r"(no|nope|nahi|नहीं|இல்லை)[.!।]?", t):
        return Decision("reset" if p else "close_politely")
    if has(
        "do not cancel|don't cancel|do not return|don't return|cancel mat|वापस मत|रद्द मत"
    ):
        return Decision("reset")
    if has("cricket|match|score|मैच|மேட்ச்"):
        return Decision("redirect")
    schedule = window(t, p, today)
    if (
        schedule
        and schedule[0] == "slot"
        and not schedule[1]
        and not has("never ordered|did not order")
    ):
        return Decision("slot")
    if has(r"prepaid|\bupi\b|online|payment link|ऑनलाइन|यूपीआई|ஆன்லை|யுபிஐ") and has(
        r"don.t want|do not want|no prepaid|not prepaid|nahi chahiye|नहीं चाहिए|வேண்டாம்"
    ):
        return Decision("reset")
    if has(
        "never ordered|didn't order|did not order|not ordered|don'?t want|do not want|return it|cancel (it|order|my|karo)|^cancel$|refuse|wapas|nahi chahiye|nahi kiya|नहीं चाहिए|नहीं किया|रद्द|वापस|வேண்டாம்|ரத்து|செய்யவில்லை"
    ):
        return Decision("rto", {"reason": "Customer confirmed return"})
    if has("don't|do not|not available|can't|cannot|nahi aa|मत भेज|வர வேண்டாம்"):
        return Decision("reset")
    if has(r"prepaid|\bupi\b|online|payment link|ऑनलाइन|यूपीआई|ஆன்லை|யுபிஐ"):
        return Decision("payment-mode", {"mode": "prepaid"})
    if (
        has(
            r"\b(?:flat|house|plot|apt)\s*#?\s*\d|address|pincode|pin code|landmark|near |पता|पिनकोड|முகவரி|பின்கோடு|\b\d{5,6}\b|ke paas|के पास|அருகில்"
        )
        or p.get("draft") == "address"
    ):
        a = {k: v for k, v in p.items() if k in ("line1", "landmark", "pincode")}
        pin = re.search(r"(?<!\d)\d{5,6}(?!\d)", t)
        if pin:
            a["pincode"] = pin[0]
        s = re.sub(
            r"(?i)^.*(?:missing tha\.|it is |full address:|address[: ]+is |galat hai\.|गलत है।|தவறு\.|address:)",
            "",
            raw,
        ).strip()
        s = re.sub(
            r"(?i)(?:pin(?:\s*code)?|पिनकोड|பின்கோடு)?\s*[:\-]?\s*\b\d{5,6}\b.*", "", s
        ).strip(" ,.")
        parts = re.split(r"(?i)\b(?:near|landmark)\b\s*", s, maxsplit=1)
        if len(parts) == 2:
            parts[1] = re.sub(r"(?i)^(?:is\s+|:|-)\s*", "", parts[1])
        if len(parts) == 1 and re.search("(?i)ke paas|के पास|அருகில்", s):
            parts = re.split("(?i)ke paas|के पास|அருகில்", s)[0].rsplit(",", 1)
        if len(parts) == 2:
            a["landmark"] = parts[1].strip(" ,.")
        if re.search(r"\d", parts[0]) and len(parts[0]) >= 4:
            a["line1"] = parts[0].strip(" ,.")
        if (
            not a.get("line1")
            or not a.get("landmark")
            or not re.fullmatch("[1-9][0-9]{5}", a.get("pincode", ""))
        ):
            return Decision("details", dict(a, draft="address"))
        return Decision("address", a)
    if schedule:
        return Decision(*schedule)
    return Decision("redirect")
