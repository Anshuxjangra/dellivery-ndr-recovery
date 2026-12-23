from datetime import date

import pytest

from app.domain.state_machine import decide, lang
from app.privacy.vault import reveal, sanitize, seal

today = date(2026, 12, 24)


@pytest.mark.parametrize(
    "msg,l,slot",
    [
        ("कल शाम", "hi", "evening"),
        ("நாளை மதியம்", "ta", "afternoon"),
        ("kal subah", "hinglish", "morning"),
        ("tomorrow morning", "en", "morning"),
    ],
)
def test_languages(msg, l, slot):
    d = decide(msg, {}, today)
    assert lang(msg, "en") == l
    assert not d.execute and d.data == {"slot": slot, "date": "2026-12-25"}
    p = dict(d.data, action=d.kind)
    assert not decide("yes but wait", p, today).execute
    assert decide("हाँ, सही है", p, today).execute
    assert decide("STOP", p, today).kind == "opt-out"
    assert decide("refund", p, today).kind == "no_promise"


def test_date():
    assert decide("2026-12-27 morning", {}, today).kind == "invalid"
    assert decide("2026-12-28 morning", {}, today).kind == "invalid"


def test_privacy():
    msg = "Apt 5, Main Road 400002 me@example.org 9876543210"
    assert reveal(seal(msg)) == msg
    assert msg not in seal(msg)
    assert sanitize(None, "info", {"event": msg, "key": msg}) == {
        "event": "redacted",
        "status": None,
    }


def test_mask_and_identity():
    from app.domain.identity import write_key
    from app.privacy.tokenizer import mask

    s = "House 42, Road 5 560001 hello@example.org +91 98765 43210"
    token = mask(s)
    assert token.restore() == s
    assert token.display == "<PRIVATE_1><PIN_2><PRIVATE_3><EMAIL_4><PRIVATE_5><PHONE_6>"
    assert write_key("a", "address", {"line1": "House  1"}) == write_key(
        "a", "address", {"line1": " House 1 "}
    )
    assert write_key("a", "address", {}) != write_key("b", "address", {})
