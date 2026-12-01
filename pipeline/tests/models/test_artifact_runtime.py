"""FR-MDL-009 + FR-ING-003: TrackScorer khớp predictions seed 42 (< 1e-6), bất biến theo kích thước lô."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from pipeline.models.runtime import TrackScorer
from pipeline.schema import SCENARIO_TRACK

ONLINE_FIELDS = (
    "event_uid",
    "ts",
    "host_id",
    "os_family",
    "log_channel",
    "event_code",
    "event_category",
    "user",
    "process_name",
    "parent_process_name",
    "command_line",
    "target",
    "outcome",
    "num_args",
)


def _online_events(frame: pd.DataFrame) -> list[dict]:
    sub = frame[list(ONLINE_FIELDS)].copy()
    sub["ts"] = sub["ts"].dt.strftime("%Y-%m-%dT%H:%M:%S.%f").str[:-3] + "Z"
    return sub.astype(object).where(sub.notna(), None).to_dict("records")


def _score_in_batches(scorer: TrackScorer, events: list[dict], size: int) -> list[dict]:
    scorer.reset_buffers()
    out: list[dict] = []
    for start in range(0, len(events), size):
        out += scorer.predict(events[start : start + size])
    return out


@pytest.mark.parametrize("scenario", ["T1", "T2", "T3"])
def test_runtime_matches_precomputed(artifact_dir: Path, scenario: str) -> None:
    events = pd.read_parquet(artifact_dir / "events" / f"{scenario}.parquet")
    preds = pd.read_parquet(artifact_dir / "predictions" / f"{scenario}.parquet")
    wide = preds[preds["seed"] == 42].pivot(index="event_uid", columns="model_id", values="score_norm")
    scorer = TrackScorer.load(artifact_dir, SCENARIO_TRACK[scenario])
    out = _score_in_batches(scorer, _online_events(events), 97)
    assert len(out) == len(events)
    for o in out:
        row = wide.loc[o["event_uid"]]
        assert set(o["scores"]) == set(row.dropna().index) - {"ensemble"}
        for model_id, value in o["scores"].items():
            assert abs(value - row[model_id]) < 1e-6
        assert abs(o["ensemble"] - row["ensemble"]) < 1e-6
        assert o["is_anomaly"] == (o["ensemble"] >= scorer.tau_ens)


def test_batch_size_does_not_change_scores(artifact_dir: Path) -> None:
    events = _online_events(pd.read_parquet(artifact_dir / "events" / "T2.parquet"))
    scorer = TrackScorer.load(artifact_dir, "L")
    runs = [_score_in_batches(scorer, events, size) for size in (1, 500, len(events))]
    for other in runs[1:]:
        for a, b in zip(runs[0], other, strict=True):
            assert a["scores"] == b["scores"]
            assert a["ensemble"] == b["ensemble"]


def test_prediction_shape_matches_ml_service_contract(artifact_dir: Path) -> None:
    events = pd.read_parquet(artifact_dir / "events" / "T3.parquet")
    scorer = TrackScorer.load(artifact_dir, "W")
    out = scorer.predict(_online_events(events))
    keys = {
        "event_uid",
        "scores",
        "raw_scores",
        "ensemble",
        "is_anomaly",
        "models_used",
        "shap_top5",
        "explanation_status",
        "attack_candidates",
    }
    assert all(set(o) == keys for o in out)
    anomalies = [o for o in out if o["is_anomaly"]]
    assert anomalies and all(len(o["shap_top5"]) == 5 for o in anomalies)
    assert all(o["shap_top5"] == [] for o in out if not o["is_anomaly"])
    assert {"feature", "label_vi", "value", "contribution"} == set(anomalies[0]["shap_top5"][0])
    assert any(c["source"] == "rule" for o in out for c in o["attack_candidates"])


def test_sequence_buffer_needs_history(artifact_dir: Path) -> None:
    scorer = TrackScorer.load(artifact_dir, "W")
    if "deeplog" not in scorer.models:
        pytest.skip("không có torch")
    event = {"host_id": "h_new", "event_code": "1", "process_name": "cmd.exe"}
    out = scorer.predict([dict(event, event_uid=f"e{i}") for i in range(11)])
    assert "deeplog" not in out[9]["models_used"]
    assert "deeplog" in out[10]["models_used"]
    assert "lstm_sup" not in out[10]["models_used"]


def test_shap_additivity_recorded(artifact_dir: Path) -> None:
    manifest = json.loads((artifact_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["xai"]["explainers"] == {"W": "xgb", "L": "iforest"}
    assert all(err < 1e-3 for err in manifest["xai"]["additivity_max_error"].values())


def test_registry_marks_t2_supervised_na(artifact_dir: Path) -> None:
    registry = json.loads((artifact_dir / "model_registry.json").read_text(encoding="utf-8"))
    by_key = {(e["track"], e["model_id"]): e for e in registry}
    for model_id in ("rf", "xgb", "lstm_sup"):
        assert by_key[("L", model_id)]["status"] == "N/A"
        assert by_key[("L", model_id)]["reason"] == "NO_POSITIVE_IN_TRAIN"
    assert np.isclose(sum(by_key[("W", "ensemble")]["weights"].values()), 1.0)
    assert np.isclose(sum(by_key[("L", "ensemble")]["weights"].values()), 1.0)
