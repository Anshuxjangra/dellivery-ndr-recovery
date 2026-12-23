from datetime import date

import pytest

from app.domain.copy import LANG, say
from app.domain.state_machine import decide

TODAY = date(2026, 12, 23)
PENDING = {"action": "reattempt", "date": "2026-12-24", "slot": "morning"}


@pytest.mark.parametrize(
    "text",
    [
        "not tomorrow morning",
        "कल शाम नहीं",
        "நாளை காலை வேண்டாம்",
        "kal subah nahi",
        "I don't want prepaid",
        "online nahi chahiye",
        "don't return it",
        "yes, wait",
        "yes?",
    ],
)
def test_rejection_never_approves_or_proposes_return(text):
    result = decide(text, PENDING, TODAY)
    assert not result.execute
    assert result.kind not in {"reattempt", "rto", "payment-mode"}
    assert not decide("yes", result.data, TODAY).execute


@pytest.mark.parametrize(
    "text",
    [
        "मुझे मैसेज मत भेजो",
        "செய்தி அனுப்ப வேண்டாம்",
        "msg band karo",
        "Please, STOP!",
        "do not text me",
    ],
)
def test_contact_withdrawal_has_priority(text):
    result = decide(text, PENDING, TODAY)
    assert result.kind == "opt-out" and result.execute


@pytest.mark.parametrize(
    ("text", "offset"),
    [
        ("Friday evening", 2),
        ("day after tomorrow evening", 2),
        ("நாளை மறுநாள் மாலை", 2),
        ("शुक्रवार शाम", 2),
        ("Main ghar pe nahi tha, kal shaam", 1),
        ("tmrw evening", 1),
    ],
)
def test_dates(text, offset):
    result = decide(text, {}, TODAY)
    assert result.kind == "reattempt" and not result.execute
    assert result.data == {"date": f"2026-12-{23 + offset}", "slot": "evening"}


@pytest.mark.parametrize(
    "text",
    ["Sunday morning", "Monday evening", "2026-02-30 morning", "next Friday afternoon"],
)
def test_reject_unavailable_days(text):
    assert decide(text, PENDING, TODAY).kind == "invalid"


@pytest.mark.parametrize(
    ("text", "keep", "correction"),
    [
        ("tomorrow morning or evening", {"date": "2026-12-24"}, "evening"),
        ("today or tomorrow evening", {"slot": "evening"}, "tomorrow"),
    ],
)
def test_disambiguate_then_reconfirm(text, keep, correction):
    result = decide(text, PENDING, TODAY)
    assert result.kind == "slot" and result.data == keep
    assert not decide("yes", keep, TODAY).execute
    revised = decide(correction, keep, TODAY)
    assert revised.kind == "reattempt" and not revised.execute
    assert revised.data == {"date": "2026-12-24", "slot": "evening"}
    assert decide("yes", dict(action=revised.kind, **revised.data), TODAY).execute
    for language in LANG:
        assert say("ask_day", language) and say("ask_time", language)
