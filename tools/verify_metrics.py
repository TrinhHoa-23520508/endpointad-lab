"""Tính lại metric từ predictions/*.parquet và so với metrics.json (FR-MDL-006, sai số < 1e-6).

`python tools/verify_metrics.py artifacts/<run_id>` → thoát 0 nếu khớp; đồng thời kiểm ensemble seed trực tuyến
tính lại từ điểm thành phần + `models/<track>/ensemble.json` (FR-MDL-005).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline.models.ensemble import combine  # noqa: E402
from pipeline.models.metrics import point_metrics  # noqa: E402

TOLERANCE = 1e-6
SCENARIO_TRACK = {"T1": "W", "T2": "L", "T3": "W"}
SCORE_METRICS = ("precision", "recall", "f1", "fpr", "specificity", "auc_roc", "auc_pr", "precision_at_100")


def _close(a: float | None, b: float | None) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) < TOLERANCE


def verify_metrics(root: Path) -> list[str]:
    metrics = json.loads((root / "metrics.json").read_text(encoding="utf-8"))
    errors: list[str] = []
    cache: dict[str, tuple[pd.DataFrame, pd.DataFrame]] = {}
    for row in metrics["results"]:
        scenario = row["scenario"]
        if scenario not in cache:
            cache[scenario] = _load(root, scenario)
        events, preds = cache[scenario]
        part = preds[(preds["model_id"] == row["model_id"]) & (preds["seed"] == row["seed"])]
        merged = part.merge(events, on="event_uid", how="inner")
        if row["variant"] == "dedup":
            merged = merged[~merged["dup_in_train"].fillna(False).astype(bool)]
        merged = _ordered(merged, events)
        values, _ = point_metrics(
            merged["label"].to_numpy(dtype=np.int64),
            merged["score_norm"].to_numpy(),
            merged["score_raw"].to_numpy(),
            merged["event_uid"].tolist(),
            row["tau"],
        )
        for name in SCORE_METRICS:
            if not _close(values[name], row["metrics"].get(name)):
                errors.append(
                    f"{scenario}/{row['variant']}/{row['model_id']}/seed{row['seed']} {name}: "
                    f"{row['metrics'].get(name)} ≠ {values[name]}"
                )
    return errors


def _ordered(merged: pd.DataFrame, events: pd.DataFrame) -> pd.DataFrame:
    order = {uid: i for i, uid in enumerate(events["event_uid"])}
    return merged.assign(_o=merged["event_uid"].map(order)).sort_values("_o").drop(columns="_o")


def _load(root: Path, scenario: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    events = pd.read_parquet(root / "events" / f"{scenario}.parquet")
    if "dup_in_train" not in events.columns:
        events["dup_in_train"] = False
    events = events[["event_uid", "label", "dup_in_train"]]
    preds = pd.read_parquet(root / "predictions" / f"{scenario}.parquet")
    return events, preds


def verify_ensemble(root: Path, online_seed: int) -> list[str]:
    errors = []
    for scenario, track in SCENARIO_TRACK.items():
        path = root / "predictions" / f"{scenario}.parquet"
        if not path.is_file():
            continue
        ens_cfg = json.loads((root / "models" / track / "ensemble.json").read_text(encoding="utf-8"))
        preds = pd.read_parquet(path)
        wide = preds[preds["seed"] == online_seed].pivot(index="event_uid", columns="model_id", values="score_norm")
        components = {m: wide[m].to_numpy() for m in wide.columns if m != "ensemble"}
        recomputed = combine(components, ens_cfg["weights"])
        diff = float(np.nanmax(np.abs(recomputed - wide["ensemble"].to_numpy())))
        if not diff < TOLERANCE:
            errors.append(f"{scenario}: ensemble tính lại lệch {diff:.3e}")
    return errors


def _utf8_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def main(argv: list[str] | None = None) -> int:
    _utf8_console()
    parser = argparse.ArgumentParser(description="Tính lại metric từ predictions và so với metrics.json")
    parser.add_argument("artifact_dir", type=Path)
    args = parser.parse_args(argv)
    manifest: dict[str, Any] = json.loads((args.artifact_dir / "manifest.json").read_text(encoding="utf-8"))
    errors = verify_metrics(args.artifact_dir) + verify_ensemble(args.artifact_dir, manifest.get("online_seed", 42))
    for err in errors[:50]:
        print(f"FAIL {err}")
    if errors:
        print(f"RESULT: FAIL ({len(errors)} sai lệch)")
        return 1
    print("RESULT: PASS (metric và ensemble khớp, sai số < 1e-6)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
