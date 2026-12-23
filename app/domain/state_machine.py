import re
from dataclasses import dataclass, field
from datetime import date, timedelta

type Payload = dict[str, str]


def lang(t: str, prev: str) -> str:
    if re.search("[஀-௿]", t):
        return "ta"
    if re.search("[ऀ-ॿ]", t):
        return "hi"
    if re.search(
        r"\b(hai|karo|kar|kya|kal|aaj|parso[n]?|haan|bhej|nahi|nhi|tha|tum|mujhe|bhai|chahiye|sahi|batao|mera|aap|lunga|kaun|aana|theek|paas)\b",
        t,
    ):
        return "hinglish"
    return (
        "en"
        if re.search(
            r"\b(yes|please|no|tomorrow|my|the|you|want|send|can|is|i|today|correct)\b",
            t,
        )
        else prev
    )


@dataclass
class Decision:
    kind: str
    data: Payload = field(default_factory=dict)
    execute: bool = False


def allowed(day: date, today: date) -> bool:
    return 0 <= (day - today).days <= 3 and day.weekday() != 6


def decide(raw: str, p: Payload, today: date) -> Decision:
    t = " ".join(raw.lower().replace("’", "'").split())

    def has(pattern: str) -> bool:
        return bool(re.search(pattern, t))

    if has(
        r"^(please )?stop\b(?! wasting)|unsubscribe|do not contact|don't contact|do not message|opt[ -]?out|stop (messaging|contacting|sending|texting)|मैसेज बंद|संदेश बंद|நிறுத்து|message mat"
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
    if has("cricket|match|score|मैच|மேட்ச்"):
        return Decision("redirect")
    a = {k: v for k, v in p.items() if k in ("date", "slot")}
    found_slots = []
    for slot, pattern in [
        ("morning", "morning|subah|subha|सुबह|காலை"),
        ("afternoon", "afternoon|dopahar|dopहर|dophar|दोपहर|மதியம்"),
        ("evening", "evening|shaam|sham|शाम|மாலை"),
    ]:
        if has(pattern):
            found_slots.append(slot)
            a["slot"] = slot
    if len(found_slots) > 1:
        return Decision("slot")
    for n, pattern in [
        (2, "day after tomorrow|parso|परस|மறுநாள்"),
        (1, r"tomorrow|\bkal\b|कल|நாளை"),
        (0, r"\btoday\b|\baaj\b|आज|இன்று"),
    ]:
        if has(pattern):
            a["date"] = (today + timedelta(days=n)).isoformat()
            break
    if m := re.search(r"\d{4}-\d\d-\d\d", t):
        a["date"] = m[0]
    if a and (
        a != {k: v for k, v in p.items() if k in ("date", "slot")}
        or has("reschedule|delivery|deliver|bhej|भेज|அனுப்ப")
    ):
        if "date" in a:
            try:
                if not allowed(date.fromisoformat(a["date"]), today):
                    return Decision("invalid")
            except ValueError:
                return Decision("invalid")
        return Decision("reattempt" if len(a) == 2 else "slot", a)
    return Decision("redirect")
