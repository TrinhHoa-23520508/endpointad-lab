"""Huấn luyện mọi mô hình theo track × seed, hiệu chỉnh trên validation, chấm điểm các kịch bản test."""

from __future__ import annotations

import logging
import shutil
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from pipeline.models import sequence as seq
from pipeline.models.calibrate import POLICY_P2, choose_policy, choose_tau, ecdf_normalize, fit_ecdf
from pipeline.models.classic import build_classic
from pipeline.models.config import CLASSIC_MODELS, SEQUENCE_MODELS, ExpConfig
from pipeline.models.data_io import TRACK_SCENARIOS, TrackData
from pipeline.models.ensemble import combine, search_weights, uniform_weights
from pipeline.models.features import FeaturePipeline
from pipeline.schema import SUPERVISED_MODELS

log = logging.getLogger(__name__)

NO_POSITIVE_IN_TRAIN = "NO_POSITIVE_IN_TRAIN"
DISABLED = "DISABLED_IN_CONFIG"
TRAIN_FAILED = "TRAIN_FAILED"
INFER_SAMPLE = 1000
INFER_REPEATS = 5


@dataclass
class ModelOutcome:
    model_id: str
    status: str = "OK"
    reason: str | None = None
    tau: float | None = None
    policy: str | None = None
    quantiles: np.ndarray | None = None
    train_seconds: float | None = None
    infer_ms: float | None = None
    note: str | None = None
    val_norm: np.ndarray | None = None
    raw: dict[str, np.ndarray] = field(default_factory=dict)
    norm: dict[str, np.ndarray] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return self.status == "OK"

    @property
    def family(self) -> str:
        return "sequence" if self.model_id in SEQUENCE_MODELS else "classic"


@dataclass
class SeedRun:
    seed: int
    outcomes: dict[str, ModelOutcome]
    weights: dict[str, float] = field(default_factory=dict)
    ens_tau: float = 1.0
    ens_val: np.ndarray | None = None
    ens: dict[str, np.ndarray] = field(default_factory=dict)
    val_norms: dict[str, np.ndarray] = field(default_factory=dict)

    def ok_models(self) -> list[str]:
        return sorted(m for m, o in self.outcomes.items() if o.ok)


@dataclass
class OnlineModels:
    """Đối tượng seed trực tuyến được xuất vào `models/<track>/`."""

    classic: dict[str, Any] = field(default_factory=dict)
    sequence: seq.SequenceModels | None = None


@dataclass
class TrackRun:
    track: str
    policy: str
    data: TrackData
    pipeline: FeaturePipeline
    val_labels: np.ndarray
    features: dict[str, np.ndarray]
    seeds: dict[int, SeedRun] = field(default_factory=dict)
    online: OnlineModels = field(default_factory=OnlineModels)
    candidates: dict[int, OnlineModels] = field(default_factory=dict)
    spilled: dict[int, Path] = field(default_factory=dict)

    def keep(self, seed: int) -> OnlineModels:
        return self.candidates.setdefault(seed, OnlineModels())

    def spill(self, seed: int, folder: Path) -> None:
        """Chuyển mô hình ứng viên của một seed ra đĩa để RAM chỉ giữ một seed tại một thời điểm."""
        models = self.candidates.pop(seed, None)
        if models is None:
            return
        path = folder / f"{self.track}-{seed}.joblib"
        joblib.dump(models, path)
        self.spilled[seed] = path

    def use_online_seed(self, seed: int) -> None:
        """Chốt seed trực tuyến: giữ mô hình của seed đó, bỏ mô hình (và tệp tạm) của các seed khác."""
        if seed in self.candidates:
            self.online = self.candidates[seed]
        elif seed in self.spilled:
            self.online = joblib.load(self.spilled[seed])
        else:
            self.online = OnlineModels()
        for path in self.spilled.values():
            path.unlink(missing_ok=True)
        self.candidates, self.spilled = {}, {}


def keeps_models(cfg: ExpConfig, seed: int) -> bool:
    """online_seed cố định → chỉ giữ mô hình seed đó; "auto" (None) → giữ mọi seed tới khi chọn xong."""
    return cfg.online_seed is None or seed == cfg.online_seed


def train_track(data: TrackData, cfg: ExpConfig) -> TrackRun:
    t0 = time.perf_counter()
    fp = FeaturePipeline(cfg.features).fit(data.train)
    features = {"train": fp.transform(data.train), "val": fp.transform(data.val)}
    for scenario, frame in data.scenarios.items():
        features[scenario] = fp.transform(frame)
    log.info("track %s: %d đặc trưng (%.1fs)", data.track, len(fp.feature_names_), time.perf_counter() - t0)
    val_labels = data.val["label"].to_numpy(dtype=np.int64)
    policy = POLICY_P2 if data.track == "L" else choose_policy(val_labels, cfg.calibration.p1_min_val_positives)
    run = TrackRun(data.track, policy, data, fp, val_labels, features)
    spill_dir = _spill_dir(cfg)
    for seed in cfg.seeds:
        run.seeds[seed] = _train_seed(run, cfg, seed)
        if spill_dir is not None:
            run.spill(seed, spill_dir)
    if cfg.online_seed is not None:
        run.use_online_seed(cfg.online_seed)
    return run


def _spill_dir(cfg: ExpConfig) -> Path | None:
    """online_seed auto với nhiều seed: mô hình ứng viên mỗi seed nằm trên đĩa tới khi chọn xong (giữ RAM thấp)."""
    if cfg.online_seed is not None or len(cfg.seeds) < 2:
        return None
    cfg.work_dir.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix="candidates-", dir=cfg.work_dir))


def remove_spill_dirs(work_dir: Path) -> None:
    for folder in work_dir.glob("candidates-*"):
        shutil.rmtree(folder, ignore_errors=True)


def _train_seed(run: TrackRun, cfg: ExpConfig, seed: int) -> SeedRun:
    outcomes: dict[str, ModelOutcome] = {}
    for model_id in CLASSIC_MODELS:
        outcomes[model_id] = _classic(run, cfg, model_id, seed)
    outcomes.update(_sequence(run, cfg, seed))
    seed_run = SeedRun(seed, outcomes)
    for outcome in outcomes.values():
        if outcome.ok:
            _calibrate(outcome, run, cfg)
    _fit_ensemble(seed_run, run, cfg)
    return seed_run


def _labels_train(run: TrackRun) -> np.ndarray:
    return run.data.train["label"].to_numpy(dtype=np.int64)


def _classic(run: TrackRun, cfg: ExpConfig, model_id: str, seed: int) -> ModelOutcome:
    outcome = ModelOutcome(model_id)
    if not cfg.model_enabled(model_id):
        return _na(outcome, DISABLED)
    y = _labels_train(run)
    if model_id in SUPERVISED_MODELS and y.sum() == 0:
        return _na(outcome, NO_POSITIVE_IN_TRAIN)
    start = time.perf_counter()
    try:
        model = build_classic(model_id, seed, cfg.model_params(model_id)).fit(run.features["train"], y)
    except Exception as exc:  # BR-14: mô hình lỗi → N/A, mô hình khác chạy tiếp
        log.exception("huấn luyện %s/%s seed %d lỗi", run.track, model_id, seed)
        return _na(outcome, f"{TRAIN_FAILED}:{type(exc).__name__}")
    outcome.train_seconds = time.perf_counter() - start
    outcome.raw["val"] = model.score(run.features["val"])
    for scenario in TRACK_SCENARIOS[run.track]:
        if scenario in run.features:
            outcome.raw[scenario] = model.score(run.features[scenario])
    outcome.infer_ms = _infer_ms(lambda x: model.score(x), run.features[_primary(run)][:INFER_SAMPLE])
    if keeps_models(cfg, seed):
        run.keep(seed).classic[model_id] = model
    log.info("%s/%s seed %d: %.1fs", run.track, model_id, seed, outcome.train_seconds)
    return outcome


def _sequence(run: TrackRun, cfg: ExpConfig, seed: int) -> dict[str, ModelOutcome]:
    outcomes = {m: ModelOutcome(m) for m in SEQUENCE_MODELS}
    enabled = [m for m in SEQUENCE_MODELS if cfg.model_enabled(m)]
    for m in SEQUENCE_MODELS:
        if m not in enabled:
            _na(outcomes[m], DISABLED)
        elif not seq.TORCH_AVAILABLE:
            _na(outcomes[m], seq.TORCH_UNAVAILABLE)
    if "lstm_sup" in enabled and _labels_train(run).sum() == 0:
        _na(outcomes["lstm_sup"], NO_POSITIVE_IN_TRAIN)
    trainable = [m for m in enabled if outcomes[m].ok]
    if not trainable:
        return outcomes
    streams = _streams(run)
    models = seq.SequenceModels(vocab=streams["vocab"])
    trainers = {"deeplog": seq.train_deeplog, "lstm_sup": seq.train_lstm_sup}
    for model_id in trainable:
        start = time.perf_counter()
        try:
            net, net_cfg, note = trainers[model_id](
                streams["train"], streams["val"], models.vocab.size, cfg.model_params(model_id), seed
            )
        except Exception as exc:
            log.exception("huấn luyện %s/%s seed %d lỗi", run.track, model_id, seed)
            _na(outcomes[model_id], f"{TRAIN_FAILED}:{type(exc).__name__}")
            continue
        outcomes[model_id].train_seconds = time.perf_counter() - start
        outcomes[model_id].note = note
        models.attach(model_id, net.state_dict(), net_cfg)
    _score_sequences(run, models, outcomes)
    if keeps_models(cfg, seed) and models.model_ids:
        run.keep(seed).sequence = models
    return outcomes


def _streams(run: TrackRun) -> dict[str, Any]:
    fp = run.pipeline
    train_keys = fp.log_keys(run.data.train)
    vocab = seq.KeyVocab.build(train_keys)
    out: dict[str, Any] = {"vocab": vocab}
    for split, frame, keys in (("train", run.data.train, train_keys), ("val", run.data.val, None)):
        keys = keys if keys is not None else fp.log_keys(frame)
        out[split] = seq.HostStreams.build(
            frame["host_id"].tolist(), vocab.encode(keys), frame["label"].to_numpy(dtype=np.int64)
        )
    return out


def score_frame_sequences(
    models: seq.SequenceModels, fp: FeaturePipeline, frame: pd.DataFrame
) -> dict[str, np.ndarray]:
    """Chấm điểm một split/kịch bản như một luồng mới (bộ đệm rỗng), theo thứ tự (ts, event_uid)."""
    return models.score_stream({}, frame["host_id"].tolist(), fp.log_keys(frame))


def _score_sequences(run: TrackRun, models: seq.SequenceModels, outcomes: dict[str, ModelOutcome]) -> None:
    frames = {"val": run.data.val, **run.data.scenarios}
    for name, frame in frames.items():
        scores = score_frame_sequences(models, run.pipeline, frame)
        for model_id, values in scores.items():
            outcomes[model_id].raw[name] = values
    primary = run.data.scenarios[_primary(run)].head(INFER_SAMPLE)
    for model_id in models.model_ids:
        single = seq.SequenceModels(vocab=models.vocab, configs=models.configs, h=models.h, g=models.g)
        single.window = models.window
        setattr(single, model_id, getattr(models, model_id))
        outcomes[model_id].infer_ms = _infer_ms(lambda f, s=single: score_frame_sequences(s, run.pipeline, f), primary)
        if np.all(np.isnan(outcomes[model_id].raw["val"])):
            _na(outcomes[model_id], "INSUFFICIENT_SEQUENCE_LENGTH")


def _calibrate(outcome: ModelOutcome, run: TrackRun, cfg: ExpConfig) -> None:
    """BR-04: ECDF và τ chỉ từ validation."""
    outcome.quantiles = fit_ecdf(outcome.raw["val"], cfg.calibration.n_quantiles)
    outcome.val_norm = ecdf_normalize(outcome.raw["val"], outcome.quantiles)
    threshold = choose_tau(outcome.val_norm, run.val_labels, run.policy, cfg.calibration.p2_quantile)
    outcome.tau, outcome.policy = threshold.tau, threshold.policy
    for scenario, raw in outcome.raw.items():
        if scenario != "val":
            outcome.norm[scenario] = ecdf_normalize(raw, outcome.quantiles)


def _fit_ensemble(seed_run: SeedRun, run: TrackRun, cfg: ExpConfig) -> None:
    ok = seed_run.ok_models()
    val_norms = {m: seed_run.outcomes[m].val_norm for m in ok}
    seed_run.val_norms = val_norms
    if run.policy == POLICY_P2 or run.val_labels.sum() == 0:
        seed_run.weights = uniform_weights(ok)
    else:
        seed_run.weights, _ = search_weights(val_norms, run.val_labels, cfg.ensemble_grid)
    seed_run.ens_val = combine(val_norms, seed_run.weights)
    seed_run.ens_tau = choose_tau(seed_run.ens_val, run.val_labels, run.policy, cfg.calibration.p2_quantile).tau
    for scenario in run.data.scenarios:
        norms = {m: seed_run.outcomes[m].norm[scenario] for m in ok}
        seed_run.ens[scenario] = combine(norms, seed_run.weights)


def _primary(run: TrackRun) -> str:
    return TRACK_SCENARIOS[run.track][0]


def _na(outcome: ModelOutcome, reason: str) -> ModelOutcome:
    outcome.status, outcome.reason = "N/A", reason
    return outcome


def _infer_ms(fn: Any, sample: Any) -> float | None:
    if len(sample) == 0:
        return None
    timings = []
    for _ in range(INFER_REPEATS):
        start = time.perf_counter()
        fn(sample)
        timings.append((time.perf_counter() - start) * 1000.0 * INFER_SAMPLE / len(sample))
    return float(np.median(timings))
