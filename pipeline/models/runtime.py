"""Thư viện chấm điểm dùng chung offline/online (ARTIFACT_CONTRACT §4, ML_SERVICE_CONTRACT §2).

ml-service CHỈ gọi `TrackScorer`; cùng biến đổi, ECDF, trọng số, τ như khi tính `predictions/*.parquet`.
Không import torch/shap ở mức module: mô hình chuỗi/SHAP vắng → bỏ qua có lý do.
"""

from __future__ import annotations

import json
import logging
import threading
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from pipeline.models.calibrate import ecdf_normalize
from pipeline.models.ensemble import combine

__all__ = ["TrackScorer", "ecdf_normalize", "frame_from_events"]

log = logging.getLogger(__name__)

SEQUENCE_MODEL_IDS = ("deeplog", "lstm_sup")
ATTACK_RULES_FILE = "attack_rules.json"


def frame_from_events(events: Sequence[Mapping[str, Any]]) -> pd.DataFrame:
    return pd.DataFrame.from_records([dict(e) for e in events])


class TrackScorer:
    track: str
    models: list[str]
    tau_ens: float
    weights: dict[str, float]

    def __init__(self, track: str, artifact_dir: Path) -> None:
        self.track = track
        self.artifact_dir = Path(artifact_dir)
        self.models = []
        self.tau_ens = 1.0
        self.weights = {}
        self.run_id: str | None = None
        self._pipeline: Any = None
        self._classic: dict[str, Any] = {}
        self._sequence: Any = None
        self._quantiles: dict[str, np.ndarray] = {}
        self._explainer: Any = None
        self._attack: Any = None
        self._states: dict[str, Any] = {}
        self._lock = threading.Lock()

    @classmethod
    def load(cls, artifact_dir: Path, track: str) -> TrackScorer:
        scorer = cls(track, Path(artifact_dir))
        scorer._load()
        return scorer

    def _load(self) -> None:
        root = self.artifact_dir
        model_dir = root / "models" / self.track
        registry = json.loads((root / "model_registry.json").read_text(encoding="utf-8"))
        manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
        self.run_id = manifest.get("run_id")
        entries = {e["model_id"]: e for e in registry if e["track"] == self.track and e["status"] == "OK"}
        if not entries:
            raise FileNotFoundError(f"artifact không có mô hình cho track {self.track}")
        ensemble = json.loads((model_dir / "ensemble.json").read_text(encoding="utf-8"))
        ecdf = json.loads((model_dir / "ecdf.json").read_text(encoding="utf-8"))
        self.tau_ens = float(ensemble["tau"])
        self._pipeline = joblib.load(model_dir / "feature_pipeline.joblib")
        for model_id in ("iforest", "pca", "rf", "xgb"):
            if model_id in entries:
                self._classic[model_id] = joblib.load(model_dir / f"{model_id}.joblib")
        self._sequence = _load_sequence(model_dir, [m for m in SEQUENCE_MODEL_IDS if m in entries])
        loaded_seq = self._sequence.model_ids if self._sequence is not None else []
        self.models = [m for m in (*self._classic, *loaded_seq)]
        self._quantiles = {m: np.asarray(ecdf[m]["quantiles"], dtype=np.float64) for m in self.models}
        self.weights = {m: float(w) for m, w in ensemble["weights"].items() if m in self.models}
        self._explainer = _load_explainer(self, model_dir, entries)
        self._attack = _load_attack(root)

    def reset_buffers(self) -> None:
        with self._lock:
            self._states = {}

    def predict(self, events: list[dict]) -> list[dict]:
        if not events:
            return []
        frame = frame_from_events(events)
        X = self._pipeline.transform(frame)
        raw: dict[str, np.ndarray] = {m: model.score(X) for m, model in self._classic.items()}
        if self._sequence is not None:
            hosts = [str(h) for h in frame["host_id"]] if "host_id" in frame.columns else [""] * len(frame)
            with self._lock:
                raw.update(self._sequence.score_stream(self._states, hosts, self._pipeline.log_keys(frame)))
        norms = {m: ecdf_normalize(raw[m], self._quantiles[m]) for m in raw}
        ens = combine(norms, self.weights)
        anomalies = ens >= self.tau_ens
        shap_rows = self._shap(X, anomalies)
        return [
            self._prediction(events[i], i, raw, norms, float(ens[i]), shap_rows.get(i, [])) for i in range(len(events))
        ]

    def _shap(self, X: np.ndarray, anomalies: np.ndarray) -> dict[int, list[dict[str, Any]]]:
        idx = np.flatnonzero(anomalies)
        if self._explainer is None or idx.size == 0:
            return {}
        return dict(zip(idx.tolist(), self._explainer.top_k(X[idx], 5), strict=True))

    def _prediction(
        self,
        event: Mapping[str, Any],
        i: int,
        raw: dict[str, np.ndarray],
        norms: dict[str, np.ndarray],
        ens: float,
        shap_top: list[dict[str, Any]],
    ) -> dict[str, Any]:
        used = [m for m in self.models if m in norms and not np.isnan(norms[m][i])]
        is_anomaly = bool(ens >= self.tau_ens)
        return {
            "event_uid": event.get("event_uid"),
            "scores": {m: float(norms[m][i]) for m in used},
            "raw_scores": {m: float(raw[m][i]) for m in used},
            "ensemble": ens,
            "is_anomaly": is_anomaly,
            "models_used": used,
            "shap_top5": shap_top if is_anomaly else [],
            "explanation_status": "OK" if self._explainer is not None else "N/A",
            "attack_candidates": self._attack.candidates(event) if self._attack is not None else [],
        }


def _load_sequence(model_dir: Path, model_ids: list[str]) -> Any:
    if not model_ids:
        return None
    try:
        from pipeline.models.sequence import SequenceModels
    except ImportError:
        log.warning("không nạp được mô hình chuỗi – TORCH_UNAVAILABLE")
        return None
    return SequenceModels.load(model_dir, model_ids)


def _load_explainer(scorer: TrackScorer, model_dir: Path, entries: Mapping[str, Any]) -> Any:
    model_id = next((m for m, e in entries.items() if e.get("explainer")), None)
    if model_id is None or model_id not in scorer._classic:
        return None
    labels_path = model_dir / "feature_labels.vi.json"
    labels = json.loads(labels_path.read_text(encoding="utf-8")) if labels_path.is_file() else {}
    try:
        from pipeline.xai.shap_explain import ShapExplainer

        return ShapExplainer(model_id, scorer._classic[model_id], scorer._pipeline.feature_names_, labels)
    except ImportError:
        log.warning("thiếu thư viện shap – explanation_status=N/A")
        return None


def _load_attack(root: Path) -> Any:
    from pipeline.xai.attack import AttackMapper, load_rules_file

    catalog_path = root / "attack_catalog.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8")) if catalog_path.is_file() else []
    return AttackMapper(load_rules_file(root / "models" / ATTACK_RULES_FILE), catalog)
