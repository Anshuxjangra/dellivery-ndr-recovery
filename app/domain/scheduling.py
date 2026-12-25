"""Extract unambiguous delivery windows relative to the caller's IST date."""

import re
from datetime import date, timedelta

SLOTS = {
    "morning": r"\b(?:morning|mrng|mornin|subah|subha|subeh|savera)\b|सुबह|सवेरे|காலை",
    "afternoon": r"\b(?:afternoon|noon|dopahar|dopहर|dophar|dopehar)\b|दोपहर|மதியம்",
    "evening": r"\b(?:evening|evng|shaam|sham)\b|शाम|மாலை",
}
WEEKDAYS = (
    r"\bmonday\b|सोमवार|திங்கள்",
    r"\btuesday\b|मंगलवार|செவ்வாய்",
    r"\bwednesday\b|बुधवार|புதன்",
    r"\bthursday\b|गुरुवार|வியாழன்",
    r"\bfriday\b|शुक्रवार|வெள்ளி",
    r"\bsaturday\b|शनिवार|சனி",
    r"\bsunday\b|रविवार|ஞாயிறு",
)
RELATIVE = {
    2: r"\b(?:day after tomorrow|parso[n]?)\b|परसों?|நாளை\s*மறுநாள்|மறுநாள்",
    1: r"\b(?:tomorrow|tommorow|tomorow|tmrw|tmr|kal)\b|कल|நாளை",
    0: r"\b(?:today|aaj)\b|आज|இன்று",
}
ISO = r"\b\d{4}-\d\d-\d\d\b"
CALENDAR = re.compile(
    r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b(?:,?\s+(\d{4})\b)?"
)
MONTHS = [
    "jan",
    "feb",
    "mar",
    "apr",
    "may",
    "jun",
    "jul",
    "aug",
    "sep",
    "oct",
    "nov",
    "dec",
]
CLOCK = re.compile(r"\b\d{1,2}(?::\d\d\b|\s*(?:a\.?m|p\.?m|baje|बजे|மணி)(?!\w))")
NEGATIVE = r"\b(?:not|never|cannot|can.t|don.t|nahi|nhi|mat)\b|नहीं|मत भेज|வேண்டாம்|முடியாது"


def allowed(day: date, today: date) -> bool:
    return 0 <= (day - today).days <= 3 and day.weekday() != 6


def window(t: str, p: dict[str, str], today: date) -> tuple[str, dict[str, str]] | None:
    # Only use an alternative after a clearly rejected first clause.
    clauses = re.split(r"\s*(?:[,;।]|\bbut\b|\binstead\b|लेकिन|ஆனால்)\s*", t, maxsplit=1)
    if (
        len(clauses) == 2
        and re.search(NEGATIVE, clauses[0])
        and clauses[1]
        and not re.search(NEGATIVE, clauses[1])
    ):
        p = {k: v for k, v in p.items() if k in ("date", "slot")}
        if any(re.search(pattern, clauses[0]) for pattern in SLOTS.values()):
            p.pop("slot", None)
        if any(
            re.search(pattern, clauses[0])
            for pattern in (*RELATIVE.values(), *WEEKDAYS, ISO, CALENDAR.pattern)
        ):
            p.pop("date", None)
        t = clauses[1]
    slots = {k for k, pat in SLOTS.items() if re.search(pat, t)}
    dates = set(re.findall(ISO, t))
    rest = t
    for match in CALENDAR.finditer(t):
        day, month, year = match.groups()
        number = MONTHS.index(month[:3]) + 1
        # Only infer the next year when the three-day window crosses December.
        inferred = today.year + int(today.month == 12 and number == 1)
        try:
            dates.add(
                date(int(year) if year else inferred, number, int(day)).isoformat()
            )
        except ValueError:
            return "invalid", {}
    # Never reuse an old date for ambiguous numeric dates, or an old time for
    # a clock time that the carrier's three named windows cannot guarantee.
    if (slots or p.get("date")) and re.search(
        r"\b\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?\b", re.sub(ISO, "", t)
    ):
        return "slot", {}
    # Consume longer day phrases before matching the embedded "tomorrow".
    for offset, pattern in RELATIVE.items():
        rest, count = re.subn(pattern, " ", rest)
        if count:
            dates.add((today + timedelta(days=offset)).isoformat())
    for index, pat in enumerate(WEEKDAYS):
        if re.search(pat, rest):
            dates.add(
                (today + timedelta(days=(index - today.weekday()) % 7)).isoformat()
            )
    if CLOCK.search(t) and not slots:
        if not dates and p.get("date"):
            dates.add(p["date"])
        p = {k: v for k, v in p.items() if k != "slot"}
        if not dates:
            return "slot", {}
    if not (slots or dates):
        return None
    # A past absence explains the missed attempt, not a refusal of a future slot.
    request = re.sub(r"\b(?:nahi|nhi) (?:tha|thi|the)\b|नहीं (?:था|थी|थे)", "", t)
    if re.search(NEGATIVE, request):
        return "slot", {}
    if re.search(
        r"\b(?:next week|next monday|next tuesday|next wednesday|next thursday|next friday|next saturday|next sunday)\b",
        t,
    ):
        return "invalid", {}
    result = {}
    for field, values in [("date", dates), ("slot", slots)]:
        if len(values) == 1:
            result[field] = next(iter(values))
        elif not values and field in p:
            result[field] = p[field]
    if "date" in result:
        try:
            if not allowed(date.fromisoformat(result["date"]), today):
                return "invalid", {}
        except ValueError:
            return "invalid", {}
    return ("reattempt" if len(result) == 2 else "slot"), result
