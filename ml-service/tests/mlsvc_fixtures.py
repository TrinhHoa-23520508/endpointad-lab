from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.config import LlmProviderConfig, Settings

RUN_OLD = "20261128-1000-demo000"
RUN_NEW = "20261129-1400-demo000"


class FakeScorer:
    def __init__(self, run_dir: Path, track: str) -> None:
        self.track = track
        self.run_dir = run_dir
        self.models = ["iforest", "pca", "rf", "xgb"] if track == "W" else ["iforest", "pca"]
        self.tau_ens = 0.95
        self.weights = {m: 1.0 for m in self.models}

    def predict(self, events: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [self._one(event) for event in events]

    def _one(self, event: dict[str, Any]) -> dict[str, Any]:
        is_anomaly = "lsass" in (event.get("command_line") or "")
        score = 0.99 if is_anomaly else 0.10
        return {
            "event_uid": event["event_uid"],
            "scores": {m: score for m in self.models},
            "raw_scores": {m: score for m in self.models},
            "ensemble": score,
            "is_anomaly": is_anomaly,
            "models_used": list(self.models),
            "shap_top5": [{"feature": "cmd_tfidf_enc", "label_vi": "x", "value": 1.0, "contribution": 0.3}]
            if is_anomaly
            else [],
            "explanation_status": "OK",
            "attack_candidates": [],
        }


def write_run(artifact_dir: Path, run_id: str, tracks: tuple[str, ...] = ("W", "L")) -> Path:
    run_dir = artifact_dir / run_id
    (run_dir / "models").mkdir(parents=True)
    manifest = {"run_id": run_id, "contract_version": "1.0", "synthetic": True}
    (run_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    registry = [
        {"model_id": "iforest", "track": t, "family": "classic", "status": "OK", "tau": 0.9, "files": []}
        for t in tracks
    ]
    (run_dir / "model_registry.json").write_text(json.dumps(registry), encoding="utf-8")
    return run_dir


def make_settings(artifact_dir: Path, active_run_id: str | None = None, api_key: str = "") -> Settings:
    return Settings(
        artifact_dir=artifact_dir,
        active_run_id=active_run_id,
        llm_primary=LlmProviderConfig("gemini" if api_key else "", "", api_key),
        llm_fallback=LlmProviderConfig("", "", ""),
    )


def event(uid: str = "e1", command_line: str = "cmd.exe /c dir", **overrides: Any) -> dict[str, Any]:
    base = {
        "event_uid": uid,
        "ts": "2026-11-20T09:14:03.120Z",
        "host_id": "h_0a1b2c3d",
        "os_family": "windows",
        "log_channel": "sysmon",
        "event_code": "1",
        "event_category": "process",
        "user": "u_0a1b2c3d",
        "process_name": "powershell.exe",
        "parent_process_name": "winword.exe",
        "command_line": command_line,
        "target": None,
        "outcome": None,
        "num_args": 5,
    }
    base.update(overrides)
    return base
