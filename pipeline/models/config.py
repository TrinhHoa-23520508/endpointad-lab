"""Cấu hình thực nghiệm `configs/exp.yaml` (kiểu có tên, sai → CONFIG_INVALID)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from pipeline.common.errors import CONFIG_INVALID, PipelineError
from pipeline.schema import ONLINE_SEED, SEEDS

AUTO_ONLINE_SEED = "auto"

CLASSIC_MODELS: tuple[str, ...] = ("iforest", "pca", "rf", "xgb")
SEQUENCE_MODELS: tuple[str, ...] = ("deeplog", "lstm_sup")


@dataclass(frozen=True)
class FeatureConfig:
    tfidf_max_features: int = 500
    tfidf_ngram_min: int = 3
    tfidf_ngram_max: int = 5
    top_event_codes: int = 30
    top_processes: int = 200
    beth_flags: bool = True


@dataclass(frozen=True)
class CalibrationConfig:
    n_quantiles: int = 1001
    p1_min_val_positives: int = 30
    p2_quantile: float = 0.99


@dataclass(frozen=True)
class XaiConfig:
    shap_top_k: int = 5
    additivity_sample: int = 100
    llm_top_alerts: int = 50
    alert_gap_seconds: int = 60
    attack_rules: str = "configs/attack_rules.yaml"
    include_draft_rules: bool = False


@dataclass(frozen=True)
class ExpConfig:
    data_dir: Path
    work_dir: Path
    seeds: tuple[int, ...] = SEEDS
    online_seed: int | None = ONLINE_SEED  # None = "auto": chọn seed tốt nhất theo AUC-PR validation
    synthetic: bool = False
    git_commit: str = "auto"
    features: FeatureConfig = field(default_factory=FeatureConfig)
    calibration: CalibrationConfig = field(default_factory=CalibrationConfig)
    ensemble_grid: tuple[float, ...] = (0.0, 0.25, 0.5, 0.75, 1.0)
    models: dict[str, dict[str, Any]] = field(default_factory=dict)
    xai: XaiConfig = field(default_factory=XaiConfig)
    notes: tuple[str, ...] = ()  # free-text deviations copied into manifest.deviations (e.g. a sampled quick test)

    def model_params(self, model_id: str) -> dict[str, Any]:
        params = dict(self.models.get(model_id, {}))
        params.pop("enabled", None)
        return params

    def model_enabled(self, model_id: str) -> bool:
        return bool(self.models.get(model_id, {}).get("enabled", True))


def load_config(path: Path | str) -> ExpConfig:
    path = Path(path)
    if not path.is_file():
        raise PipelineError(CONFIG_INVALID, f"không thấy tệp cấu hình {path}", "Kiểm tra đường dẫn --config")
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(raw, dict):
        raise PipelineError(CONFIG_INVALID, f"{path} phải là mapping YAML")
    try:
        return _build(raw)
    except (TypeError, ValueError) as exc:
        raise PipelineError(CONFIG_INVALID, f"{path}: {exc}", "Đối chiếu với configs/exp.yaml mẫu") from exc


def _build(raw: dict[str, Any]) -> ExpConfig:
    for key in ("data_dir", "work_dir"):
        if key not in raw:
            raise ValueError(f"thiếu khóa bắt buộc '{key}'")
    seeds = tuple(int(s) for s in raw.get("seeds", SEEDS))
    raw_online = raw.get("online_seed", ONLINE_SEED)
    online_seed = None if str(raw_online).lower() == AUTO_ONLINE_SEED else int(raw_online)
    if online_seed is not None and online_seed not in seeds:
        raise ValueError(f"online_seed {online_seed} phải nằm trong seeds {seeds}")
    unknown = set(raw.get("models", {})) - set(CLASSIC_MODELS) - set(SEQUENCE_MODELS)
    if unknown:
        raise ValueError(f"mô hình không hỗ trợ: {sorted(unknown)}")
    return ExpConfig(
        data_dir=Path(raw["data_dir"]),
        work_dir=Path(raw["work_dir"]),
        seeds=seeds,
        online_seed=online_seed,
        synthetic=bool(raw.get("synthetic", False)),
        git_commit=str(raw.get("git_commit", "auto")),
        features=FeatureConfig(**raw.get("features", {})),
        calibration=CalibrationConfig(**raw.get("calibration", {})),
        ensemble_grid=tuple(float(w) for w in raw.get("ensemble", {}).get("grid", (0.0, 0.25, 0.5, 0.75, 1.0))),
        models={k: dict(v or {}) for k, v in raw.get("models", {}).items()},
        xai=XaiConfig(**raw.get("xai", {})),
        notes=tuple(str(n) for n in raw.get("notes", []) or ()),
    )
