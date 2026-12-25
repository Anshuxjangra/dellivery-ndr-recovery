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


@pytest.mark.parametrize(
    ("text", "day", "slot"),
    [
        ("24th December mrng", "2026-12-24", "morning"),
        ("25 Dec 2026 shaam", "2026-12-25", "evening"),
        ("tomorow மாலை", "2026-12-24", "evening"),
        ("kal afternoon please", "2026-12-24", "afternoon"),
        ("நாளை evening", "2026-12-24", "evening"),
        ("कल evng", "2026-12-24", "evening"),
    ],
)
def test_mixed_script_and_calendar_dates(text, day, slot):
    result = decide(text, {}, TODAY)
    assert result.kind == "reattempt" and result.data == {"date": day, "slot": slot}
    assert not result.execute


def test_calendar_year_boundary():
    result = decide("1 Jan morning", {}, date(2026, 12, 31))
    assert result.data == {"date": "2027-01-01", "slot": "morning"}
    assert decide("31 Feb morning", PENDING, TODAY).kind == "invalid"


@pytest.mark.parametrize(
    "text",
    [
        "tomorrow 6pm",
        "kal 5 baje",
        "कल 6 बजे",
        "நாளை 5 மணி",
        "17:30 instead",
        "12/11 evening",
    ],
)
def test_specific_or_ambiguous_time_cannot_reuse_old_booking(text):
    result = decide(text, PENDING, TODAY)
    assert result.kind == "slot" and not result.execute
    assert not decide("yes", result.data, TODAY).execute


def test_clock_correction_retains_only_the_requested_new_day():
    d = decide("day after tomorrow 6pm", PENDING, TODAY)
    assert d.kind == "slot" and d.data == {"date": "2026-12-25"}
    proposal = decide("evening", d.data, TODAY)
    assert proposal.data == {"date": "2026-12-25", "slot": "evening"}
    assert not proposal.execute
