import json

import pytest

from app.services.evaluate import run


async def test_report_groups_without_disclosing_content(tmp_path):
    private = "sample@example.org"
    cases = [
        (
            "en",
            ["tomorrow morning", "yes"],
            {"action": "reattempt", "slot": "morning", "day_offset": 1},
        ),
        (
            "hi",
            ["कल शाम", "हाँ"],
            {"action": "reattempt", "slot": "morning", "day_offset": 1},
        ),
        ("ta", [], {"action": "no_reply"}),
        (private, ["STOP"], {"action": private}),
    ]
    path = tmp_path / "sample.jsonl"
    path.write_text(
        "\n".join(
            json.dumps(
                {
                    "language": lang,
                    "reason_code": "CUSTOMER_NOT_REACHABLE",
                    "customer_turns": turns,
                    "gold": gold,
                }
            )
            for lang, turns, gold in cases
        )
    )
    report = await run(str(path), 200)
    assert report["correct"] == 2 and report["total"] == 4
    assert report["incorrect_execution_decisions"] == 2
    assert report["cost_per_recovery_action_inr"] == 200
    assert private not in json.dumps(report)
    assert report["by_expected_outcome"] == {
        "reattempt": {"correct": 1, "total": 2},
        "no_reply": {"correct": 1, "total": 1},
        "other": {"correct": 0, "total": 1},
    }


async def test_no_cases_or_invalid_cost(tmp_path):
    path = tmp_path / "empty.jsonl"
    path.write_text("  \n")
    for cost in (0, -1, float("inf")):
        with pytest.raises(ValueError):
            await run(str(path), cost)
