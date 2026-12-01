"""FR-MDL-004: ECDF trên validation và chọn ngưỡng P1/P2 (BR-04: chỉ nhận mảng validation)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

N_QUANTILES = 1001
# Làm tròn điểm thô trước so khớp ECDF: sai khác ~1 ulp do BLAS theo kích thước lô không được đổi score_norm.
SCORE_DECIMALS = 9
POLICY_P1 = "P1"
POLICY_P2 = "P2"


def fit_ecdf(val_raw: np.ndarray, n_quantiles: int = N_QUANTILES) -> np.ndarray:
    scores = np.asarray(val_raw, dtype=np.float64)
    scores = scores[~np.isnan(scores)]
    if scores.size == 0:
        raise ValueError("ECDF cần ít nhất một điểm validation")
    return np.round(np.quantile(scores, np.linspace(0.0, 1.0, n_quantiles)), SCORE_DECIMALS)


def ecdf_normalize(raw: np.ndarray | list[float], quantiles: np.ndarray | list[float]) -> np.ndarray:
    """norm(s) = searchsorted(q, round(s, 9), 'right') / len(q), kẹp [0,1]; NaN giữ NaN (mô hình không khả dụng)."""
    q = np.round(np.asarray(quantiles, dtype=np.float64), SCORE_DECIMALS)
    s = np.round(np.asarray(raw, dtype=np.float64), SCORE_DECIMALS)
    norm = np.clip(np.searchsorted(q, s, side="right") / float(len(q)), 0.0, 1.0)
    return np.where(np.isnan(s), np.nan, norm)


@dataclass(frozen=True)
class Threshold:
    tau: float
    policy: str


def choose_policy(val_labels: np.ndarray, min_positives: int) -> str:
    return POLICY_P1 if int(np.nansum(val_labels)) >= min_positives else POLICY_P2


def choose_tau(val_norm: np.ndarray, val_labels: np.ndarray, policy: str, p2_quantile: float = 0.99) -> Threshold:
    """P1: τ tối đa F1 trên validation; P2: τ = phân vị 99% điểm validation âm (FPR mục tiêu 1%)."""
    norm = np.asarray(val_norm, dtype=np.float64)
    labels = np.asarray(val_labels, dtype=np.int64)
    ok = ~np.isnan(norm)
    norm, labels = norm[ok], labels[ok]
    if policy == POLICY_P1:
        return Threshold(_max_f1_tau(norm, labels), POLICY_P1)
    negatives = norm[labels == 0] if (labels == 0).any() else norm
    return Threshold(float(np.quantile(negatives, p2_quantile)), POLICY_P2)


def _max_f1_tau(norm: np.ndarray, labels: np.ndarray) -> float:
    order = np.argsort(-norm, kind="mergesort")
    sorted_scores = norm[order]
    tp = np.cumsum(labels[order])
    fp = np.cumsum(1 - labels[order])
    n_pos = labels.sum()
    last_of_group = np.r_[sorted_scores[1:] != sorted_scores[:-1], True]
    tp, fp, candidates = tp[last_of_group], fp[last_of_group], sorted_scores[last_of_group]
    f1 = np.where(tp > 0, 2 * tp / (tp + fp + n_pos), 0.0)
    return float(candidates[int(np.argmax(f1))])
