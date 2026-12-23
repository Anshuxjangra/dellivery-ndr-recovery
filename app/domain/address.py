"""Collect a replacement address without guessing between competing PINs."""

import re

PIN = re.compile(r"(?i)(?:pin(?:\s*code)?|पिनकोड|பின்கோடு)?\s*[:\-]?\s*\b([0-9]{5,6})\b")
CONTACT = re.compile(r"\S+@\S+|(?<!\d)(?:\+?91[ -]?)?[6-9](?:[ -]?\d){9}(?!\d)")


def collect(raw: str, p: dict[str, str]) -> tuple[str, dict[str, str]]:
    a = {k: v for k, v in p.items() if k in ("line1", "landmark", "pincode")}
    # Do not copy contact details into shipment address fields.
    if CONTACT.search(raw):
        return "details", dict(a, draft="address")
    if re.search(r"(?i)\bpin(?:\s*code)?\b\s*[: -]*[0-9]+", raw) and not PIN.search(
        raw
    ):
        a.pop("pincode", None)
        return "details", dict(a, draft="address")
    pins = set(PIN.findall(raw))
    if len(pins) == 1:
        a["pincode"] = pins.pop()
    elif pins or re.search(r"(?i)\bpin(?:\s*code)?\b|पिनकोड|பின்கோடு", raw):
        a.pop("pincode", None)
    s = re.sub(
        r"(?i)^.*(?:missing tha\.|it is |full address:|address[: ]+is |galat hai\.|गलत है।|தவறு\.|address:)",
        "",
        raw,
    ).strip()
    if len(pins) > 1:
        s = re.sub(
            PIN.pattern + r"\s*(?:or|या|அல்லது|/)\s*" + PIN.pattern.removeprefix("(?i)"),
            "",
            s,
        )
    s = PIN.sub("", s).strip(" ,.")
    s = re.sub(r",\s*,", ",", s)
    parts = re.split(r"(?i)\b(?:near|landmark)\b\s*", s, maxsplit=1)
    if len(parts) == 2:
        parts[1] = re.sub(r"(?i)^(?:is\s+|:|-)\s*", "", parts[1])
    if len(parts) == 1 and re.search("(?i)ke paas|के पास|அருகில்", s):
        parts = re.split("(?i)ke paas|के पास|அருகில்", s)[0].rsplit(",", 1)
        if len(parts) == 1 and a.get("line1"):
            parts = ["", parts[0]]
    if len(parts) == 2:
        a["landmark"] = parts[1].strip(" ,.")
    if re.search(r"\d", parts[0]) and len(parts[0]) >= 4:
        a["line1"] = parts[0].strip(" ,.")
    if (
        not a.get("line1")
        or not a.get("landmark")
        or not re.fullmatch("[1-9][0-9]{5}", a.get("pincode", ""))
    ):
        return "details", dict(a, draft="address")
    return "address", a


def missing(a: dict[str, str]) -> str:
    if not a.get("line1"):
        return "details"
    if not a.get("landmark"):
        return "ask_landmark"
    return "ask_pin"
