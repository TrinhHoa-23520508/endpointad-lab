"""FR-MDL-006/007: metric theo Phụ lục D (mẫu số 0 → N/A, BR-14), đường cong, lưới nhầm lẫn, tổng hợp seed."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np
from sklearn.metrics import average_precision_score, precision_recall_curve, roc_auc_score, roc_curve

METRIC_NAMES: tuple[str, ...] = (
    "precision",
    "recall",
    "f1",
    "fpr",
    "specificity",
    "auc_roc",
    "auc_pr",
    "precision_at_100",
    "train_seconds",
    "infer_ms_per_1000",
)
ZERO_DENOMINATOR = "ZERO_DENOMINATOR"
NO_POSITIVE = "NO_POSITIVE"
NO_NEGATIVE = "NO_NEGATIVE"
SINGLE_CLASS = "SINGLE_CLASS"
TEST_LT_100 = "TEST_LT_100"
NOT_APPLICABLE = "NOT_APPLICABLE"
TOP_K = 100
CURVE_MAX_POINTS = 1001
GRID = np.round(np.linspace(0.0, 1.0, 101), 2)


def _ratio(num: float, den: float, reason: str) -> tuple[float | None, str | None]:
    if den == 0:
        return None, reason
    return float(num) / float(den), None


def confusion(labels: np.ndarray, norm: np.ndarray, tau: float) -> tuple[int, int, int, int]:
    pred = norm >= tau
    pos = labels == 1
    return (int((pred & pos).sum()), int((pred & ~pos).sum()), int((~pred & ~pos).sum()), int((~pred & pos).sum()))


def ranking_order(norm: np.ndarray, raw: np.ndarray, uids: Sequence[str]) -> np.ndarray:
    """Thứ tự xếp hạng xác định: điểm chuẩn hóa giảm, điểm thô giảm, event_uid tăng."""
    return np.lexsort((np.asarray(uids, dtype=object).astype(str), -raw, -norm))


def point_metrics(
    labels: np.ndarray, norm: np.ndarray, raw: np.ndarray, uids: Sequence[str], tau: float
) -> tuple[dict[str, float | None], dict[str, str]]:
    """Metric phụ thuộc điểm (không gồm thời gian). Trả (giá trị, trạng thái N/A theo metric)."""
    labels = np.asarray(labels, dtype=np.int64)
    norm = np.asarray(norm, dtype=np.float64)
    tp, fp, tn, fn = confusion(labels, norm, tau)
    values: dict[str, float | None] = {}
    status: dict[str, str] = {}

    def put(name: str, value: float | None, reason: str | None) -> None:
        values[name] = value
        if reason:
            status[name] = f"N/A:{reason}"

    precision, r_p = _ratio(tp, tp + fp, ZERO_DENOMINATOR)
    recall, r_r = _ratio(tp, tp + fn, NO_POSITIVE)
    put("precision", precision, r_p)
    put("recall", recall, r_r)
    if precision is None or recall is None:
        put("f1", None, ZERO_DENOMINATOR)
    else:
        put("f1", 0.0 if precision + recall == 0 else 2 * precision * recall / (precision + recall), None)
    fpr, r_f = _ratio(fp, fp + tn, NO_NEGATIVE)
    put("fpr", fpr, r_f)
    put("specificity", None if fpr is None else 1.0 - fpr, r_f)
    n_pos = int(labels.sum())
    single = n_pos == 0 or n_pos == len(labels)
    put("auc_roc", None if single else float(roc_auc_score(labels, norm)), SINGLE_CLASS if single else None)
    put(
        "auc_pr",
        None if n_pos == 0 else float(average_precision_score(labels, norm)),
        NO_POSITIVE if n_pos == 0 else None,
    )
    if len(labels) < TOP_K:
        put("precision_at_100", None, TEST_LT_100)
    else:
        top = ranking_order(norm, np.asarray(raw, dtype=np.float64), uids)[:TOP_K]
        put("precision_at_100", float(labels[top].sum()) / TOP_K, None)
    return values, status


def roc_points(labels: np.ndarray, norm: np.ndarray) -> list[tuple[float, float, float]] | None:
    if len(np.unique(labels)) < 2:
        return None
    fpr, tpr, thr = roc_curve(labels, norm)
    thr = np.minimum(thr, 1.0)
    return _thin(list(zip(fpr.tolist(), tpr.tolist(), thr.tolist(), strict=True)))


def pr_points(labels: np.ndarray, norm: np.ndarray) -> list[tuple[float, float, float]] | None:
    if int(np.sum(labels)) == 0:
        return None
    precision, recall, thr = precision_recall_curve(labels, norm)
    rows = list(zip(recall[:-1].tolist(), precision[:-1].tolist(), thr.tolist(), strict=True))
    return _thin(rows)


def _thin(rows: list[tuple[float, float, float]]) -> list[tuple[float, float, float]]:
    if len(rows) <= CURVE_MAX_POINTS:
        return rows
    idx = np.unique(np.linspace(0, len(rows) - 1, CURVE_MAX_POINTS).round().astype(int))
    return [rows[i] for i in idx]


def confusion_grid(labels: np.ndarray, norm: np.ndarray) -> list[tuple[float, int, int, int, int]]:
    return [(float(t), *confusion(labels, norm, float(t))) for t in GRID]


def aggregate(per_seed: list[dict[str, Any]]) -> dict[str, Any]:
    """mean ± std trên các seed có giá trị (std mẫu, ddof=1; 1 seed → std 0)."""
    out: dict[str, Any] = {}
    for name in METRIC_NAMES:
        vals = [r["metrics"].get(name) for r in per_seed]
        ok = [v for v in vals if v is not None]
        if not ok:
            reasons = {r["status"].get(name, "N/A:" + NOT_APPLICABLE) for r in per_seed}
            reason = sorted(reasons)[0].removeprefix("N/A:") if reasons else NOT_APPLICABLE
            out[name] = {"mean": None, "std": None, "reason": reason}
            continue
        std = float(np.std(ok, ddof=1)) if len(ok) > 1 else 0.0
        out[name] = {"mean": float(np.mean(ok)), "std": std}
    return out


def per_technique_recall(
    techniques: Sequence[str | None], labels: np.ndarray, norm: np.ndarray, tau: float
) -> list[dict[str, Any]]:
    tech = np.asarray([t if isinstance(t, str) and t else "" for t in techniques], dtype=object)
    detected = norm >= tau
    rows = []
    for t in sorted({x for x in tech if x}):
        mask = (tech == t) & (labels == 1)
        n = int(mask.sum())
        hit = int((mask & detected).sum())
        rows.append({"technique_id": t, "n_events": n, "n_detected": hit, "recall": hit / n if n else None})
    return rows
