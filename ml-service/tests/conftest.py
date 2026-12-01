from __future__ import annotations

import sys
from pathlib import Path

import pytest

SERVICE_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = SERVICE_ROOT.parent
for path in (Path(__file__).resolve().parent, SERVICE_ROOT, REPO_ROOT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from app.main import create_app  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from mlsvc_fixtures import RUN_NEW, RUN_OLD, FakeScorer, make_settings, write_run  # noqa: E402


@pytest.fixture
def artifact_dir(tmp_path: Path) -> Path:
    write_run(tmp_path, RUN_OLD)
    write_run(tmp_path, RUN_NEW)
    return tmp_path


@pytest.fixture
def client(artifact_dir: Path):
    app = create_app(make_settings(artifact_dir), scorer_loader=FakeScorer)
    with TestClient(app) as test_client:
        yield test_client
