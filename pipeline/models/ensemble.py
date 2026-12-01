"""FR-MDL-005: ensemble trung bình có trọng số điểm chuẩn hóa; lưới trọng số chọn trên validation (BR-04)."""

from __future__ import annotations

import itertools
from collections.abc import Mapping, Sequence

import numpy as np
from sklearn.metrics import average_precision_score


def combine(norms: Mapping[str, np.ndarray], weights: Mapping[str, float]) -> np.ndarray:
    """Σ w_i·norm_i / Σ w_i trên mô hình có điểm (NaN = không khả dụng); Σw = 0 → trung bình đều."""
    model_ids = sorted(norms)
    stacked = np.vstack([np.asarray(norms[m], dtype=np.float64) for m in model_ids])
    available = ~np.isnan(stacked)
    w = np.array([float(weights.get(m, 0.0)) for m in model_ids], dtype=np.float64)[:, None]
    w_avail = np.where(available, w, 0.0)
    values = np.where(available, stacked, 0.0)
    w_sum = w_avail.sum(axis=0)
    weighted = (w_avail * values).sum(axis=0)
    n_avail = available.sum(axis=0)
    uniform = values.sum(axis=0) / np.maximum(n_avail, 1)
    result = np.where(w_sum > 0, weighted / np.where(w_sum > 0, w_sum, 1.0), uniform)
    return np.where(n_avail > 0, result, np.nan)


def weight_grid(model_ids: Sequence[str], grid: Sequence[float]) -> list[dict[str, float]]:
    """Mọi tổ hợp w ∈ grid có tổng 1 (thứ tự xác định)."""
    out = []
    for combo in itertools.product(grid, repeat=len(model_ids)):
        if abs(sum(combo) - 1.0) < 1e-9:
            out.append(dict(zip(model_ids, combo, strict=True)))
    return out


def uniform_weights(model_ids: Sequence[str]) -> dict[str, float]:
    return {m: 1.0 / len(model_ids) for m in model_ids}


def search_weights(
    val_norms: Mapping[str, np.ndarray], val_labels: np.ndarray, grid: Sequence[float]
) -> tuple[dict[str, float], float]:
    """P1: chọn w tối đa AUC-PR validation; hòa → tổ hợp đầu tiên."""
    labels = np.asarray(val_labels)
    model_ids = sorted(val_norms)
    best_w, best_ap = uniform_weights(model_ids), -1.0
    for weights in weight_grid(model_ids, grid):
        ap = float(average_precision_score(labels, combine(val_norms, weights)))
        if ap > best_ap + 1e-12:
            best_w, best_ap = weights, ap
    return best_w, best_ap
