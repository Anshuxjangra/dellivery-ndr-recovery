from datetime import date

import pytest

from app.domain.address import missing
from app.domain.state_machine import decide

TODAY = date(2026, 12, 23)
EXPECTED = {"line1": "Flat 2, Main Road", "landmark": "Park", "pincode": "110001"}


@pytest.mark.parametrize(
    "text",
    [
        "Flat 2, Main Road, PIN 110001, near Park",
        "110001, Flat 2, Main Road, landmark: Park",
        "Flat 2, Main Road, Park ke paas, 110001",
    ],
)
def test_field_order(text):
    result = decide(text, {}, TODAY)
    assert result.kind == "address" and result.data == EXPECTED and not result.execute


@pytest.mark.parametrize(
    "text", ["Park ke paas", "Park அருகில்", "Park के पास", "near Park"]
)
def test_landmark_followup(text):
    draft = decide("Flat 2, Main Road, PIN 110001", {}, TODAY)
    assert missing(draft.data) == "ask_landmark"
    assert decide(text, draft.data, TODAY).data == EXPECTED


def test_competing_pins():
    result = decide("Flat 2, Main Road, near Park, PIN 110001 or 110002", {}, TODAY)
    assert result.kind == "details" and missing(result.data) == "ask_pin"
    assert decide("110001", result.data, TODAY).data == EXPECTED


@pytest.mark.parametrize("value", ["9876543210", "me@example.org"])
def test_contact_not_written(value):
    result = decide(f"Flat 2, Main Road, near Park, {value}, PIN 110001", {}, TODAY)
    assert result.kind == "details" and value not in str(result.data)
