"""tools/validate_artifact.py, verify_metrics.py, make_figures.py trên artifact dựng từ fixture."""

from __future__ import annotations

import json
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for extra in (ROOT, ROOT / "tools", ROOT / "pipeline" / "tests" / "models"):
    sys.path.insert(0, str(extra))

import make_figures  # noqa: E402
import validate_artifact  # noqa: E402
import verify_metrics  # noqa: E402
from fixture_data import write_config, write_fixture  # noqa: E402

from pipeline.models.config import load_config  # noqa: E402
from pipeline.models.export import package  # noqa: E402
from pipeline.models.runner import run_experiment  # noqa: E402


@pytest.fixture(scope="module")
def artifact(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("tools")
    data = write_fixture(root / "processed")
    cfg = load_config(write_config(root / "exp.yaml", data, root / "work", root / "rules.yaml", seeds=(42,)))
    run_dir = run_experiment(cfg, datetime(2026, 11, 29, 14, 0, tzinfo=UTC))
    target, _ = package(run_dir, root / "artifacts")
    return target


def test_validate_artifact_pass(artifact: Path) -> None:
    assert validate_artifact.main([str(artifact), "--load"]) == 0


def test_validate_artifact_fails_on_missing_file(artifact: Path, tmp_path: Path) -> None:
    broken = tmp_path / artifact.name
    shutil.copytree(artifact, broken)
    (broken / "metrics.json").unlink()
    assert validate_artifact.main([str(broken)]) == 1


def test_verify_metrics_pass_and_detects_tamper(artifact: Path, tmp_path: Path) -> None:
    assert verify_metrics.main([str(artifact)]) == 0
    tampered = tmp_path / artifact.name
    shutil.copytree(artifact, tampered)
    metrics = json.loads((tampered / "metrics.json").read_text(encoding="utf-8"))
    row = next(r for r in metrics["results"] if r["metrics"].get("f1") is not None)
    row["metrics"]["f1"] += 0.01
    (tampered / "metrics.json").write_text(json.dumps(metrics), encoding="utf-8")
    assert verify_metrics.main([str(tampered)]) == 1


def test_demo_artifact_if_present() -> None:
    demos = sorted(p for p in (ROOT / "artifacts").glob("*-demo000") if (p / "manifest.json").is_file())
    if not demos:
        pytest.skip("chưa chạy python -m pipeline.demo")
    assert validate_artifact.main([str(demos[-1])]) == 0


def test_make_figures(artifact: Path, tmp_path: Path) -> None:
    assert make_figures.main([str(artifact), "--out", str(tmp_path)]) == 0


def _rewrite_ensemble_row(root: Path, change) -> None:
    import pandas as pd

    registry = json.loads((root / "model_registry.json").read_text(encoding="utf-8"))
    entries = registry if isinstance(registry, list) else registry.get("models", registry)
    tau = next(e["tau"] for e in entries if e["track"] == "W" and e["model_id"] == "ensemble")
    path = root / "predictions" / "T1.parquet"
    pred = pd.read_parquet(path)
    row = pred.index[(pred["model_id"] == "ensemble") & (pred["seed"] == 42)][0]
    change(pred, row, tau)
    pred.to_parquet(path, index=False)


def test_validate_artifact_tolerates_float_rounding_at_tau(artifact: Path, tmp_path: Path) -> None:
    # norm nhỏ hơn τ chỉ ~1e-16 (làm tròn số thực): is_anomaly False hay True đều hợp lệ.
    def just_below(pred, row, tau):
        pred.loc[row, "score_norm"] = tau - 2e-16
        pred.loc[row, "is_anomaly"] = not pred.loc[row, "is_anomaly"]

    edge = tmp_path / "edge" / artifact.name
    shutil.copytree(artifact, edge)
    _rewrite_ensemble_row(edge, just_below)
    assert validate_artifact.main([str(edge)]) == 0

    def clearly_wrong(pred, row, tau):
        far = pred.index[
            (pred["model_id"] == "ensemble") & (pred["seed"] == 42) & ((pred["score_norm"] - tau).abs() > 1e-6)
        ]
        pred.loc[far[0], "is_anomaly"] = not bool(pred.loc[far[0], "score_norm"] >= tau)

    wrong = tmp_path / "wrong" / artifact.name
    shutil.copytree(artifact, wrong)
    _rewrite_ensemble_row(wrong, clearly_wrong)
    assert validate_artifact.main([str(wrong)]) == 1
