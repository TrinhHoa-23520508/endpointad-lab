"""Fixture dùng chung: dữ liệu tí hon + một artifact nhỏ dựng một lần mỗi phiên test."""

from __future__ import annotations

import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from fixture_data import write_config, write_fixture  # noqa: E402

from pipeline.models.config import ExpConfig, load_config  # noqa: E402
from pipeline.models.export import package  # noqa: E402
from pipeline.models.runner import run_experiment  # noqa: E402

FIXED_NOW = datetime(2026, 11, 29, 14, 0, tzinfo=UTC)


@pytest.fixture(scope="session")
def processed_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return write_fixture(tmp_path_factory.mktemp("processed"))


@pytest.fixture(scope="session")
def exp_config(processed_dir: Path, tmp_path_factory: pytest.TempPathFactory) -> ExpConfig:
    root = tmp_path_factory.mktemp("cfg")
    path = write_config(root / "exp.yaml", processed_dir, root / "work", root / "rules.yaml")
    return load_config(path)


@pytest.fixture(scope="session")
def artifact_dir(exp_config: ExpConfig, tmp_path_factory: pytest.TempPathFactory) -> Path:
    run_dir = run_experiment(exp_config, FIXED_NOW)
    target, _ = package(run_dir, tmp_path_factory.mktemp("artifacts"))
    return target
