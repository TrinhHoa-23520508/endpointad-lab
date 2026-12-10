"""FR-MDL-002: mô hình cổ điển; `score(X)` trả điểm thô, lớn hơn = bất thường hơn (ARTIFACT_CONTRACT §4)."""

from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.decomposition import PCA
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

SCORE_CHUNK = 100_000


class IForestModel:
    model_id = "iforest"
    supervised = False

    def __init__(self, seed: int, n_estimators: int = 200, max_samples: int = 256, n_jobs: int = -1) -> None:
        self.estimator = IsolationForest(
            n_estimators=n_estimators,
            max_samples=max_samples,
            contamination="auto",
            random_state=seed,
            n_jobs=n_jobs,
        )

    def fit(self, X: np.ndarray, y: np.ndarray | None = None) -> IForestModel:
        self.estimator.fit(X)
        return self

    def score(self, X: np.ndarray) -> np.ndarray:
        return -self.estimator.score_samples(X).astype(np.float64)


class PCAModel:
    model_id = "pca"
    supervised = False

    def __init__(self, seed: int, variance: float = 0.95) -> None:
        self.scaler = StandardScaler()
        self.pca = PCA(n_components=variance, svd_solver="covariance_eigh", random_state=seed)

    def fit(self, X: np.ndarray, y: np.ndarray | None = None) -> PCAModel:
        # Một bản sao chuẩn hóa duy nhất; PCA làm việc tại chỗ trên bản sao đó (cùng kết quả, bớt ~1 ma trận train RAM).
        scaled = self.scaler.fit(X).transform(X)
        self.pca.set_params(copy=False).fit(scaled)
        self.pca.set_params(copy=True)
        return self

    def score(self, X: np.ndarray) -> np.ndarray:
        """Tính ở float64 theo lô: đặc trưng lưu float32 nhưng điểm PCA không được phụ thuộc cỡ lô."""
        chunks = range(0, len(X), SCORE_CHUNK)
        parts = [self._score64(np.asarray(X[i : i + SCORE_CHUNK], dtype=np.float64)) for i in chunks]
        return np.concatenate(parts) if parts else np.zeros(0, dtype=np.float64)

    def _score64(self, X: np.ndarray) -> np.ndarray:
        scaled = self.scaler.transform(X)
        reconstructed = self.pca.inverse_transform(self.pca.transform(scaled))
        return np.sum((scaled - reconstructed) ** 2, axis=1).astype(np.float64)


class RFModel:
    model_id = "rf"
    supervised = True

    def __init__(self, seed: int, n_estimators: int = 300, min_samples_leaf: int = 2, n_jobs: int = -1) -> None:
        self.estimator = RandomForestClassifier(
            n_estimators=n_estimators,
            class_weight="balanced_subsample",
            min_samples_leaf=min_samples_leaf,
            random_state=seed,
            n_jobs=n_jobs,
        )

    def fit(self, X: np.ndarray, y: np.ndarray | None = None) -> RFModel:
        self.estimator.fit(X, y)
        return self

    def score(self, X: np.ndarray) -> np.ndarray:
        return self.estimator.predict_proba(X)[:, 1].astype(np.float64)


class XGBModel:
    model_id = "xgb"
    supervised = True

    def __init__(self, seed: int, **params: Any) -> None:
        self.params = {
            "n_estimators": 400,
            "max_depth": 6,
            "learning_rate": 0.1,
            "subsample": 0.8,
            "tree_method": "hist",
            "n_jobs": -1,
            **params,
        }
        self.seed = seed
        self.estimator: XGBClassifier | None = None

    def fit(self, X: np.ndarray, y: np.ndarray | None = None) -> XGBModel:
        labels = np.asarray(y)
        n_pos = int(labels.sum())
        n_neg = len(labels) - n_pos
        self.estimator = XGBClassifier(
            **self.params,
            scale_pos_weight=n_neg / max(n_pos, 1),
            random_state=self.seed,
            eval_metric="logloss",
        )
        self.estimator.fit(X, labels)
        return self

    def score(self, X: np.ndarray) -> np.ndarray:
        return self.estimator.predict_proba(X)[:, 1].astype(np.float64)

    def contributions(self, X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """TreeSHAP chính xác (pred_contribs) trên đầu ra margin: trả (đóng góp [n, f], base [n])."""
        import xgboost as xgb

        booster = self.estimator.get_booster()
        contribs = booster.predict(xgb.DMatrix(X), pred_contribs=True)
        return contribs[:, :-1].astype(np.float64), contribs[:, -1].astype(np.float64)

    def margin(self, X: np.ndarray) -> np.ndarray:
        return self.estimator.predict(X, output_margin=True).astype(np.float64)


CLASSIC_FACTORIES = {
    "iforest": IForestModel,
    "pca": PCAModel,
    "rf": RFModel,
    "xgb": XGBModel,
}


def build_classic(model_id: str, seed: int, params: dict[str, Any]) -> IForestModel | PCAModel | RFModel | XGBModel:
    return CLASSIC_FACTORIES[model_id](seed=seed, **params)
