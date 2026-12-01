"""Tính trước SHAP top-5, ứng viên ATT&CK và diễn giải top-N cho artifact (seed trực tuyến)."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from pipeline.models.config import ExpConfig
from pipeline.models.train import TrackRun
from pipeline.schema import SCENARIO_TRACK, SCENARIOS
from pipeline.xai.attack import AttackMapper
from pipeline.xai.labels import build_labels
from pipeline.xai.llm import HttpLlmClient, LlmSettings, cluster_alerts, explanation_record
from pipeline.xai.shap_explain import ShapExplainer, pick_explainer_model

log = logging.getLogger(__name__)
ADDITIVITY_TOLERANCE = 1e-3


@dataclass
class XaiOutputs:
    shap_rows: list[dict[str, Any]] = field(default_factory=list)
    attack_rows: list[dict[str, Any]] = field(default_factory=list)
    explanations: list[dict[str, Any]] = field(default_factory=list)
    explainers: dict[str, str] = field(default_factory=dict)
    additivity: dict[str, float] = field(default_factory=dict)
    techniques: set[str] = field(default_factory=set)


def build_explainer(run: TrackRun) -> ShapExplainer | None:
    model_id = pick_explainer_model(run.track, run.online.classic)
    if model_id is None:
        return None
    labels = build_labels(run.pipeline.feature_names_)
    return ShapExplainer(model_id, run.online.classic[model_id], run.pipeline.feature_names_, labels)


def precompute(runs: Mapping[str, TrackRun], cfg: ExpConfig, mapper: AttackMapper) -> XaiOutputs:
    out = XaiOutputs()
    client = _llm_client()
    explainers = {track: build_explainer(run) for track, run in runs.items()}
    for track, explainer in explainers.items():
        if explainer is not None:
            out.explainers[track] = explainer.model_id
            out.additivity[track] = _additivity(explainer, runs[track], cfg)
    for scenario in SCENARIOS:
        run = runs.get(SCENARIO_TRACK[scenario])
        if run is None or scenario not in run.data.scenarios:
            continue
        _scenario(out, run, scenario, explainers[run.track], mapper, cfg, client)
    return out


def _llm_client() -> HttpLlmClient | None:
    settings = LlmSettings.from_env()
    if settings is None:
        log.info("không cấu hình LLM – sinh diễn giải bản mẫu (llm_model=template)")
        return None
    log.info("LLM precompute qua %s/%s", settings.provider, settings.model)
    return HttpLlmClient(settings)


def _additivity(explainer: ShapExplainer, run: TrackRun, cfg: ExpConfig) -> float:
    X = run.features[next(iter(run.data.scenarios))]
    rng = np.random.default_rng(cfg.online_seed)
    sample = rng.choice(len(X), size=min(cfg.xai.additivity_sample, len(X)), replace=False)
    err = explainer.additivity_error(X[np.sort(sample)])
    if err >= ADDITIVITY_TOLERANCE:
        log.warning("SHAP additivity %s sai số %.2e ≥ 1e-3", explainer.model_id, err)
    return err


def _scenario(
    out: XaiOutputs,
    run: TrackRun,
    scenario: str,
    explainer: ShapExplainer | None,
    mapper: AttackMapper,
    cfg: ExpConfig,
    client: HttpLlmClient | None,
) -> None:
    frame = run.data.scenarios[scenario]
    seed_run = run.seeds[cfg.online_seed]
    ens = seed_run.ens[scenario]
    idx = np.flatnonzero(ens >= seed_run.ens_tau)
    shap_by_row: dict[int, list[dict[str, Any]]] = {}
    if explainer is not None and idx.size:
        shap_by_row = dict(
            zip(idx.tolist(), explainer.top_k(run.features[scenario][idx], cfg.xai.shap_top_k), strict=True)
        )
    uids = frame["event_uid"].tolist()
    for row, items in shap_by_row.items():
        for rank, item in enumerate(items, start=1):
            out.shap_rows.append(
                {"event_uid": uids[row], "scenario": scenario, "model_id": explainer.model_id, "rank": rank, **item}
            )
    records = frame.to_dict("records")
    candidates_by_row = {}
    for row, event in enumerate(records):
        cands = mapper.candidates(event)
        candidates_by_row[row] = cands
        for rank, cand in enumerate(cands, start=1):
            out.techniques.add(cand["technique_id"])
            out.attack_rows.append({"event_uid": uids[row], "scenario": scenario, "rank": rank, **cand})
    alerts = cluster_alerts(frame, ens, seed_run.ens_tau, cfg.xai.alert_gap_seconds)[: cfg.xai.llm_top_alerts]
    for rank, alert in enumerate(alerts, start=1):
        shap_top = shap_by_row.get(alert.row, [])
        cands = [
            {k: c[k] for k in ("technique_id", "name", "tactic", "confidence")} for c in candidates_by_row[alert.row]
        ]
        out.explanations.append(explanation_record(alert, rank, [records[alert.row]], shap_top, cands, client))


def shap_frame(rows: list[dict[str, Any]]) -> pd.DataFrame:
    columns = ["event_uid", "scenario", "model_id", "rank", "feature", "label_vi", "value", "contribution"]
    frame = pd.DataFrame(rows, columns=columns)
    return frame.astype({"rank": "int32", "value": "float64", "contribution": "float64"})


def attack_frame(rows: list[dict[str, Any]]) -> pd.DataFrame:
    columns = ["event_uid", "scenario", "rank", "technique_id", "name", "tactic", "confidence", "source"]
    return pd.DataFrame(rows, columns=columns).astype({"rank": "int32"})
