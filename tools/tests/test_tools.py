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
