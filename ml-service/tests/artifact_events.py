"""Đọc sự kiện từ artifact thật thành payload giống api gửi tới /predict (dùng cho test tích hợp và bench)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
EVENT_FIELDS: tuple[str, ...] = (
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


def artifact_root() -> Path:
    return Path(os.environ.get("ARTIFACT_DIR") or REPO_ROOT / "artifacts")


def latest_run_dir() -> Path | None:
    root = artifact_root()
    if not root.is_dir():
        return None
    runs = sorted((p for p in root.iterdir() if (p / "manifest.json").is_file()), reverse=True)
    return runs[0] if runs else None


def _clean(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, float) and value != value:
        return None
    if hasattr(value, "item"):
        return value.item()
    return value


def load_events(run_dir: Path, scenario: str) -> tuple[str, list[dict[str, Any]]]:
    import pandas as pd

    frame = pd.read_parquet(run_dir / "events" / f"{scenario}.parquet")
    frame = frame.sort_values(["host_id", "ts", "event_uid"], kind="stable")
    track = str(frame["track"].iloc[0])
    frame = frame.assign(ts=frame["ts"].dt.strftime("%Y-%m-%dT%H:%M:%S.%f").str[:-3] + "Z")
    frame = frame.astype(object).where(frame.notna(), None)
    events = [{key: _clean(row[key]) for key in EVENT_FIELDS} for row in frame[list(EVENT_FIELDS)].to_dict("records")]
    for event in events:
        if event["num_args"] is not None:
            event["num_args"] = int(event["num_args"])
        event["event_code"] = str(event["event_code"])
    return track, events


TOLERANCE = 1e-6
# Điểm thô lệch ~1 ulp theo kích thước lô (BLAS) có thể rơi đúng biên phân vị ECDF → lệch 1/1001.
RAW_ULP_RTOL = 1e-9
TABULAR_MODELS = frozenset({"iforest", "pca", "rf", "xgb"})
SEQUENCE_MODELS = frozenset({"deeplog", "lstm_sup"})
BATCH = 500


def _expected(run_dir: Path, scenario: str):
    import pandas as pd

    preds = pd.read_parquet(run_dir / "predictions" / f"{scenario}.parquet")
    preds = preds[preds["seed"] == 42]
    norm = preds.pivot_table(index="event_uid", columns="model_id", values="score_norm", aggfunc="first")
    raw = preds.pivot_table(index="event_uid", columns="model_id", values="score_raw", aggfunc="first")
    return norm.join(raw, rsuffix="__raw")


def _is_real_mismatch(prediction: dict[str, Any], row: Any, model_id: str) -> bool:
    if abs(prediction["scores"][model_id] - row[model_id]) < TOLERANCE:
        return False
    raw, expected_raw = prediction["raw_scores"][model_id], row[f"{model_id}__raw"]
    return abs(raw - expected_raw) > RAW_ULP_RTOL * max(1.0, abs(expected_raw))


def scenarios(run_dir: Path | None) -> list[str]:
    if run_dir is None:
        return []
    return sorted(p.stem for p in (run_dir / "events").glob("*.parquet"))


def find_mismatches(run_dir: Path, scenario: str, scorer_loader: Any) -> tuple[int, list[tuple]]:
    """FR-ING-003: điểm mô hình bảng (và ensemble khi không có mô hình chuỗi) so với predictions seed 42."""
    track, events = load_events(run_dir, scenario)
    scorer = scorer_loader(run_dir, track)
    online: list[dict[str, Any]] = []
    for start in range(0, len(events), BATCH):
        online.extend(scorer.predict(events[start : start + BATCH]))
    expected = _expected(run_dir, scenario)
    compare_ensemble = not (set(scorer.models) & SEQUENCE_MODELS)
    mismatches: list[tuple] = []
    for prediction in online:
        row = expected.loc[prediction["event_uid"]]
        for model_id in prediction["scores"]:
            if model_id in TABULAR_MODELS and _is_real_mismatch(prediction, row, model_id):
                mismatches.append((prediction["event_uid"], model_id, prediction["scores"][model_id], row[model_id]))
        if compare_ensemble and abs(prediction["ensemble"] - row["ensemble"]) >= TOLERANCE:
            mismatches.append((prediction["event_uid"], "ensemble", prediction["ensemble"], row["ensemble"]))
    return len(online) - len(events), mismatches
