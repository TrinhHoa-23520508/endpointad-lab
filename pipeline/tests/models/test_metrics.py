"""FR-MDL-006/007, BR-14: mẫu số 0 → N/A có lý do, không bao giờ thay bằng 0."""

from __future__ import annotations

import numpy as np

from pipeline.models import metrics as M


def test_zero_denominator_is_na() -> None:
    labels = np.zeros(10, dtype=int)
    norm = np.linspace(0, 0.5, 10)
    values, status = M.point_metrics(labels, norm, norm, [str(i) for i in range(10)], tau=0.9)
    assert values["precision"] is None and status["precision"] == "N/A:ZERO_DENOMINATOR"
    assert values["recall"] is None and status["recall"] == "N/A:NO_POSITIVE"
    assert values["f1"] is None
    assert values["auc_roc"] is None and values["auc_pr"] is None
    assert values["precision_at_100"] is None and status["precision_at_100"] == "N/A:TEST_LT_100"
    assert values["fpr"] == 0.0


def test_zero_is_kept_when_denominator_valid() -> None:
    labels = np.array([1, 0, 0, 0])
    norm = np.array([0.1, 0.9, 0.2, 0.3])
    values, status = M.point_metrics(labels, norm, norm, list("abcd"), tau=0.5)
    assert values["precision"] == 0.0 and "precision" not in status
    assert values["recall"] == 0.0


def test_aggregate_mean_std_and_reason() -> None:
    rows = [
        {"metrics": {"f1": 0.8, "precision": None}, "status": {"precision": "N/A:ZERO_DENOMINATOR"}},
        {"metrics": {"f1": 0.6, "precision": None}, "status": {"precision": "N/A:ZERO_DENOMINATOR"}},
    ]
    agg = M.aggregate(rows)
    assert abs(agg["f1"]["mean"] - 0.7) < 1e-12
    assert abs(agg["f1"]["std"] - np.std([0.8, 0.6], ddof=1)) < 1e-12
    assert agg["precision"] == {"mean": None, "std": None, "reason": "ZERO_DENOMINATOR"}


def test_confusion_grid_has_101_thresholds() -> None:
    grid = M.confusion_grid(np.array([0, 1]), np.array([0.2, 0.8]))
    assert len(grid) == 101
    assert grid[0][1:] == (1, 1, 0, 0)
    assert grid[-1][1:] == (0, 0, 1, 1)
