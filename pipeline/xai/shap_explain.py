"""FR-XAI-001: TreeSHAP top-k (XGBoost cho W, Isolation Forest cho L); đóng góp > 0 = đẩy về bất thường."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

EXPLAINER_BY_TRACK: dict[str, tuple[str, ...]] = {"W": ("xgb", "iforest"), "L": ("iforest",)}


class ShapExplainer:
    def __init__(self, model_id: str, model: Any, feature_names: Sequence[str], labels_vi: Mapping[str, str]) -> None:
        self.model_id = model_id
        self.model = model
        self.feature_names = list(feature_names)
        self.labels_vi = dict(labels_vi)
        self._tree = None
        if model_id == "iforest":
            import shap

            self._tree = shap.TreeExplainer(model.estimator)

    def contributions(self, X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """(đóng góp [n, f] theo hướng bất thường, giá trị nền [n]) trong không gian đầu ra của explainer."""
        if self.model_id == "xgb":
            return self.model.contributions(X)
        values = np.asarray(self._tree.shap_values(X), dtype=np.float64)
        base = np.full(len(X), float(np.ravel(self._tree.expected_value)[0]))
        return -values, -base

    def additivity_error(self, X: np.ndarray) -> float:
        """max |Σ đóng góp + nền − đầu ra mô hình| (yêu cầu < 1e-3 trên mẫu 100)."""
        if len(X) == 0:
            return 0.0
        contrib, base = self.contributions(X)
        total = contrib.sum(axis=1) + base
        if self.model_id == "xgb":
            return float(np.max(np.abs(total - self.model.margin(X))))
        from sklearn.ensemble._iforest import _average_path_length

        c = float(_average_path_length([self.model.estimator.max_samples_])[0])
        reconstructed = 2.0 ** (total / c)
        return float(np.max(np.abs(reconstructed - self.model.score(X))))

    def top_k(self, X: np.ndarray, k: int = 5) -> list[list[dict[str, Any]]]:
        if len(X) == 0:
            return []
        contrib, _ = self.contributions(X)
        out = []
        for row in range(len(X)):
            order = np.lexsort((np.arange(contrib.shape[1]), -np.abs(contrib[row])))[:k]
            out.append(
                [
                    {
                        "feature": self.feature_names[j],
                        "label_vi": self.labels_vi.get(self.feature_names[j], self.feature_names[j]),
                        "value": float(X[row, j]),
                        "contribution": float(contrib[row, j]),
                    }
                    for j in order
                ]
            )
        return out


def pick_explainer_model(track: str, available: Mapping[str, Any]) -> str | None:
    for model_id in EXPLAINER_BY_TRACK.get(track, ()):
        if model_id in available:
            return model_id
    return None
