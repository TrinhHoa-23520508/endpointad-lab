"""Fixture tổng hợp nhỏ cho test pipeline.data (không đọc data/raw)."""

from __future__ import annotations

from pathlib import Path

import pytest

from pipeline.data.anonymize import Anonymizer
from pipeline.data.beth import BETH_FILES
from pipeline.data.synth import run_synth
from pipeline.tests.data.data_fixtures import beth_rows

TEST_KEY = "unit-test-key"


@pytest.fixture(scope="session")
def synth_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("synth") / "processed"
    run_synth(out, seed=42)
    return out


@pytest.fixture
def anonymizer() -> Anonymizer:
    return Anonymizer(TEST_KEY)


@pytest.fixture
def beth_dir(tmp_path: Path) -> Path:
    root = tmp_path / "beth"
    root.mkdir()
    hosts = {"train": "host-a", "val": "host-b", "test": "host-c"}
    for split, name in BETH_FILES.items():
        beth_rows(hosts[split], 12, evil_every=3 if split == "test" else 0).to_csv(root / name, index=False)
    return root
