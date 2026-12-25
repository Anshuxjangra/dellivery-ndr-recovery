from datetime import date

import pytest

from app.domain.copy import LANG, say
from app.domain.state_machine import decide, lang
from app.integrations.intent.model import Prediction
from app.services.understanding import suggest, understand

TODAY = date(2026, 12, 21)


@pytest.mark.parametrize(
    "message",
    [
        "Please don't take my package back",
        "I don't want to cancel",
        "cancel mat karna",
        "wapas nahi bhejna",
        "वापस मत भेजना",
        "ரத்து செய்ய வேண்டாம்",
        "cancel the payment link",
        "I already paid online",
        "no payment link please",
        "card se nahi pay karna",
    ],
)
async def test_negation_revokes_stale_approval(message):
    for pending in ({}, {"action": "rto", "reason": "Customer confirmed return"}):
        result, _ = await understand(message, pending, TODAY)
        assert result.kind == "reset" and not result.execute
        assert not decide("yes", result.data, TODAY).execute


@pytest.mark.parametrize(
    "message",
    [
        "I never ordered this. Take the package back",
        "Maine order nahi kiya, cancel karo",
        "मैंने ऑर्डर नहीं किया। रद्द कीजिए।",
        "இனி வேண்டாம், திருப்பி அனுப்புங்கள்.",
    ],
)
def test_disputed_order_requires_a_return_confirmation(message):
    proposal = decide(message, {}, TODAY)
    assert proposal.kind == "rto" and not proposal.execute
    assert decide("yes", dict(action=proposal.kind, **proposal.data), TODAY).execute


@pytest.mark.parametrize(
    "message",
    [
        "Cancel or deliver tomorrow evening?",
        "reschedule or return it",
        "payment link or take it back",
        "kal shaam ya wapas",
        "कल शाम या वापस",
        "நாளை மாலை அல்லது ரத்து",
    ],
)
def test_mixed_return_requests_clear_pending_slot(message):
    pending = {"action": "reattempt", "date": "2026-12-22", "slot": "morning"}
    result = decide(message, pending, TODAY)
    assert result.kind == "clarify_action" and not result.data and not result.execute
    assert not decide("yes", result.data, TODAY).execute
    for language in LANG:
        assert say(result.kind, language)


def test_change_of_intent_discards_address_fields():
    draft = {"draft": "address", "line1": "Flat 9, Example Road", "pincode": "110016"}
    result = decide("tomorrow afternoon instead", draft, TODAY)
    assert result.data == {"date": "2026-12-22", "slot": "afternoon"}
    assert result.kind == "reattempt" and not result.execute


@pytest.mark.parametrize(
    ("message", "kind", "language"),
    [
        ("Please fix the building location", "details", "en"),
        ("makan ka number badal do", "details", "hinglish"),
        ("Can I speak to a support person?", "human", "en"),
        ("debit card se payment karna hai", "payment-mode", "hinglish"),
        ("thodi der baad mein aana", "slot", "hinglish"),
    ],
)
def test_paraphrases_never_authorize_changes(message, kind, language):
    result = decide(message, {}, TODAY)
    assert result.kind == kind and not result.execute
    assert lang(message.lower(), "en") == language


@pytest.mark.parametrize(
    ("message", "intent"),
    [
        ("I already paid by debit card", "payment-mode"),
        ("Don't take this box back", "rto"),
        ("कार्ड से भुगतान नहीं करना", "payment-mode"),
        ("wapis mat lena", "rto"),
        ("கார்டு வேண்டாம்", "payment-mode"),
    ],
)
def test_negation_blocks_even_high_confidence_model_suggestions(message, intent):
    assert suggest(message.lower(), Prediction(intent, "en", 0.99, 0.5)) is None
