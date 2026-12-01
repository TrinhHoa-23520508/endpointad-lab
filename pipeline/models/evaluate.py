"""FR-MDL-006..008: predictions, metrics.json, đường cong, lưới nhầm lẫn, ablation từ kết quả huấn luyện."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from pipeline.models import metrics as M
from pipeline.models.calibrate import choose_tau
from pipeline.models.ensemble import combine, uniform_weights
from pipeline.models.train import SeedRun, TrackRun
from pipeline.schema import MODEL_IDS, SCENARIO_TRACK, SCENARIOS
from pipeline.xai.attack import INJECTED_SOURCES

ENSEMBLE = "ensemble"
VARIANTS = ("full", "dedup")
DATA_SOURCE_MISSING = "DATA_SOURCE_MISSING"


@dataclass(frozen=True)
class ModelScores:
    raw: np.ndarray
    norm: np.ndarray
    tau: float


def scenario_scores(seed_run: SeedRun, scenario: str) -> dict[str, ModelScores]:
    out = {
        m: ModelScores(o.raw[scenario], o.norm[scenario], float(o.tau))
        for m, o in seed_run.outcomes.items()
        if o.ok and scenario in o.norm
    }
    ens = seed_run.ens[scenario]
    out[ENSEMBLE] = ModelScores(ens, ens, float(seed_run.ens_tau))
    return out


def predictions_frame(run: TrackRun, scenario: str) -> pd.DataFrame:
    uids = run.data.scenarios[scenario]["event_uid"].to_numpy(dtype=object)
    parts = []
    for seed, seed_run in sorted(run.seeds.items()):
        for model_id, s in scenario_scores(seed_run, scenario).items():
            ok = ~np.isnan(s.norm)
            parts.append(
                pd.DataFrame(
                    {
                        "event_uid": uids[ok],
                        "model_id": model_id,
                        "seed": np.int32(seed),
                        "score_raw": s.raw[ok].astype(np.float64),
                        "score_norm": s.norm[ok].astype(np.float64),
                        "is_anomaly": s.norm[ok] >= s.tau,
                    }
                )
            )
    frame = pd.concat(parts, ignore_index=True)
    frame["seed"] = frame["seed"].astype("int32")
    return frame


def _variant_mask(frame: pd.DataFrame, variant: str) -> np.ndarray:
    if variant == "full" or "dup_in_train" not in frame.columns:
        return np.ones(len(frame), dtype=bool)
    return ~frame["dup_in_train"].fillna(False).to_numpy(dtype=bool)


def evaluate_rows(runs: Mapping[str, TrackRun]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    results, aggregates = [], []
    for scenario in SCENARIOS:
        run = runs.get(SCENARIO_TRACK[scenario])
        for variant in VARIANTS:
            for model_id in MODEL_IDS:
                per_seed = [] if run is None else _seed_rows(run, scenario, variant, model_id)
                results.extend(per_seed)
                aggregates.append(_aggregate_row(run, scenario, variant, model_id, per_seed))
    return results, aggregates


def _seed_rows(run: TrackRun, scenario: str, variant: str, model_id: str) -> list[dict[str, Any]]:
    frame = run.data.scenarios[scenario]
    mask = _variant_mask(frame, variant)
    labels = frame["label"].to_numpy(dtype=np.int64)
    uids = frame["event_uid"].to_numpy(dtype=object)
    rows = []
    for seed, seed_run in sorted(run.seeds.items()):
        scores = scenario_scores(seed_run, scenario).get(model_id)
        if scores is None:
            continue
        keep = mask & ~np.isnan(scores.norm)
        values, status = M.point_metrics(labels[keep], scores.norm[keep], scores.raw[keep], uids[keep], scores.tau)
        outcome = seed_run.outcomes.get(model_id)
        values["train_seconds"] = outcome.train_seconds if outcome else None
        values["infer_ms_per_1000"] = outcome.infer_ms if outcome else None
        if outcome is None:
            status["train_seconds"] = status["infer_ms_per_1000"] = f"N/A:{M.NOT_APPLICABLE}"
        rows.append(
            {
                "scenario": scenario,
                "variant": variant,
                "model_id": model_id,
                "seed": seed,
                "policy": run.policy,
                "tau": scores.tau,
                "n_events": int(keep.sum()),
                "metrics": values,
                "status": status,
            }
        )
    return rows


def _aggregate_row(
    run: TrackRun | None, scenario: str, variant: str, model_id: str, per_seed: list[dict[str, Any]]
) -> dict[str, Any]:
    base = {"scenario": scenario, "variant": variant, "model_id": model_id, "n_seeds": len(per_seed)}
    if run is None:
        return {**base, "policy": None, "status": "N/A", "reason": DATA_SOURCE_MISSING, "metrics": {}}
    if not per_seed:
        return {**base, "policy": run.policy, "status": "N/A", "reason": _na_reason(run, model_id), "metrics": {}}
    return {**base, "policy": run.policy, "status": "OK", "reason": None, "metrics": M.aggregate(per_seed)}


def _na_reason(run: TrackRun, model_id: str) -> str:
    for seed_run in run.seeds.values():
        outcome = seed_run.outcomes.get(model_id)
        if outcome is not None and outcome.reason:
            return outcome.reason
    return M.NOT_APPLICABLE


def per_technique(
    runs: Mapping[str, TrackRun], online_seed: int, catalog: Mapping[str, Mapping[str, Any]]
) -> list[dict]:
    run = runs.get("W")
    if run is None or "T3" not in run.data.scenarios:
        return []
    frame = run.data.scenarios["T3"]
    labels = frame["label"].to_numpy(dtype=np.int64)
    injected = frame["label_source"].astype(str).isin(INJECTED_SOURCES).to_numpy()
    techniques = [t if inj else None for t, inj in zip(_column(frame, "attack_technique"), injected, strict=True)]
    tactics = _tactics(frame)
    rows = []
    for model_id, s in scenario_scores(run.seeds[online_seed], "T3").items():
        norm = np.nan_to_num(s.norm, nan=-1.0)
        for row in M.per_technique_recall(techniques, labels, norm, s.tau):
            tactic = catalog.get(row["technique_id"], {}).get("tactic") or tactics.get(row["technique_id"])
            rows.append({"scenario": "T3", "model_id": model_id, "tactic": tactic, **row})
    return rows


def _column(frame: pd.DataFrame, name: str) -> list[Any]:
    return frame[name].tolist() if name in frame.columns else [None] * len(frame)


def _tactics(frame: pd.DataFrame) -> dict[str, str]:
    if "attack_tactic" not in frame.columns:
        return {}
    sub = frame.dropna(subset=["attack_technique", "attack_tactic"])
    return dict(zip(sub["attack_technique"], sub["attack_tactic"], strict=True))


def curve_tables(runs: Mapping[str, TrackRun], online_seed: int) -> dict[str, list[tuple[float, float, float]]]:
    """{`<scenario>_<model>_roc|pr`: điểm}; seed trực tuyến, variant full; không tính được → bỏ tệp."""
    out = {}
    for scenario, _run, labels, scores in _online_views(runs, online_seed):
        for model_id, s in scores.items():
            ok = ~np.isnan(s.norm)
            roc = M.roc_points(labels[ok], s.norm[ok])
            pr = M.pr_points(labels[ok], s.norm[ok])
            if roc is not None:
                out[f"{scenario}_{model_id}_roc"] = roc
            if pr is not None:
                out[f"{scenario}_{model_id}_pr"] = pr
    return out


def confusion_rows(runs: Mapping[str, TrackRun], online_seed: int) -> list[tuple[Any, ...]]:
    rows = []
    for scenario, _run, labels, scores in _online_views(runs, online_seed):
        for model_id, s in scores.items():
            ok = ~np.isnan(s.norm)
            rows += [(scenario, model_id, *r) for r in M.confusion_grid(labels[ok], s.norm[ok])]
    return rows


def _online_views(runs: Mapping[str, TrackRun], online_seed: int):
    for scenario in SCENARIOS:
        run = runs.get(SCENARIO_TRACK[scenario])
        if run is None or scenario not in run.data.scenarios:
            continue
        labels = run.data.scenarios[scenario]["label"].to_numpy(dtype=np.int64)
        yield scenario, run, labels, scenario_scores(run.seeds[online_seed], scenario)


def ablation_rows(runs: Mapping[str, TrackRun], online_seed: int, p2_quantile: float) -> list[dict[str, Any]]:
    run = runs.get("W")
    if run is None:
        return []
    seed_run = run.seeds[online_seed]
    configs = _ablation_configs(seed_run)
    rows = []
    for scenario in ("T1", "T3"):
        if scenario not in run.data.scenarios:
            continue
        labels = run.data.scenarios[scenario]["label"].to_numpy(dtype=np.int64)
        for name, weights in configs:
            val = combine(seed_run.val_norms, weights)
            tau = choose_tau(val, run.val_labels, run.policy, p2_quantile).tau
            norms = {m: seed_run.outcomes[m].norm[scenario] for m in seed_run.val_norms}
            score = combine(norms, weights)
            values, _ = M.point_metrics(labels, score, score, run.data.scenarios[scenario]["event_uid"].tolist(), tau)
            rows.append(
                {
                    "scenario": scenario,
                    "config": name,
                    "auc_pr": values["auc_pr"],
                    "f1": values["f1"],
                    "recall": values["recall"],
                }
            )
    return rows


def _ablation_configs(seed_run: SeedRun) -> list[tuple[str, dict[str, float]]]:
    ok = sorted(seed_run.val_norms)
    configs = [(f"single:{m}", {x: (1.0 if x == m else 0.0) for x in ok}) for m in ok]
    configs.append(("ensemble:uniform", uniform_weights(ok)))
    configs.append(("ensemble:optimal", dict(seed_run.weights)))
    for m in ok:
        rest = {x: w for x, w in seed_run.weights.items() if x != m}
        if sum(rest.values()) == 0:
            rest = uniform_weights([x for x in ok if x != m]) if len(ok) > 1 else {}
        if rest:
            configs.append((f"loo:-{m}", {**{x: 0.0 for x in ok}, **rest}))
    return configs
