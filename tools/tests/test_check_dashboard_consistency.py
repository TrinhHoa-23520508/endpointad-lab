"""NFR-DAT-002 checker: pure comparison logic (no API needed)."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import check_dashboard_consistency as C  # noqa: E402

AGGREGATE = [
    {
        "scenario": "T1",
        "variant": "full",
        "model_id": "xgb",
        "metrics": {"f1": {"mean": 0.812345, "std": 0.01}, "precision": {"mean": None, "reason": "ZERO_DENOMINATOR"}},
    },
    {"scenario": "T2", "variant": "full", "model_id": "rf", "metrics": {}},
]


def _response(f1_mean: float | None, precision_status: str = "N/A") -> dict:
    return {
        "rows": [
            {
                "modelId": "xgb",
                "metrics": {
                    "f1": {"mean": f1_mean, "std": 0.01, "status": "OK"},
                    "precision": {"mean": None, "status": precision_status},
                },
            }
        ]
    }


def test_matching_numbers_pass() -> None:
    expected = C.expected_cells(AGGREGATE, "T1", "full")
    assert C.compare(expected, C.shown_cells(_response(0.81234))) == []


def test_number_difference_at_4_digits_fails() -> None:
    expected = C.expected_cells(AGGREGATE, "T1", "full")
    problems = C.compare(expected, C.shown_cells(_response(0.8125)))
    assert problems and "xgb/f1" in problems[0]


def test_na_shown_as_zero_fails() -> None:
    expected = C.expected_cells(AGGREGATE, "T1", "full")
    response = _response(0.812345)
    response["rows"][0]["metrics"]["precision"] = {"mean": 0.0, "status": "OK"}
    problems = C.compare(expected, C.shown_cells(response))
    assert any("precision" in p for p in problems)


def test_other_scenarios_are_filtered_out() -> None:
    assert C.expected_cells(AGGREGATE, "T3", "full") == {}
