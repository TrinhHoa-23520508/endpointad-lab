from __future__ import annotations

import threading
from pathlib import Path

import pytest
from app.artifact_store import ArtifactStore
from app.errors import ApiError
from app.main import create_app
from fastapi.testclient import TestClient
from mlsvc_fixtures import RUN_NEW, RUN_OLD, FakeScorer, event, make_settings, write_run

RUN_BROKEN = "20261129-1500-broken0"


def _loader_failing_for(run_id: str):
    def load(run_dir: Path, track: str) -> FakeScorer:
        if run_dir.name == run_id:
            raise RuntimeError("corrupt joblib")
        return FakeScorer(run_dir, track)

    return load


def test_reload_switches_active_run(client: TestClient) -> None:
    response = client.post("/reload", json={"run_id": RUN_OLD})
    assert response.status_code == 200
    assert response.json()["run_id"] == RUN_OLD
    assert client.post("/predict", json={"track": "W", "events": [event()]}).json()["run_id"] == RUN_OLD


def test_reload_missing_run_keeps_old(client: TestClient) -> None:
    response = client.post("/reload", json={"run_id": "20990101-0000-nothere"})
    assert response.status_code == 422
    assert response.json()["code"] == "ARTIFACT_INCOMPLETE"
    assert client.get("/health").json()["run_id"] == RUN_NEW


def test_reload_path_traversal_rejected(client: TestClient) -> None:
    response = client.post("/reload", json={"run_id": "../etc"})
    assert response.status_code == 422
    assert client.get("/health").json()["run_id"] == RUN_NEW


def test_reload_failure_keeps_old(artifact_dir: Path) -> None:
    write_run(artifact_dir, RUN_BROKEN)
    settings = make_settings(artifact_dir, active_run_id=RUN_NEW)
    app = create_app(settings, scorer_loader=_loader_failing_for(RUN_BROKEN))
    with TestClient(app) as client:
        response = client.post("/reload", json={"run_id": RUN_BROKEN})
        assert response.status_code == 422
        assert response.json()["code"] == "ARTIFACT_INCOMPLETE"
        assert client.get("/health").json()["run_id"] == RUN_NEW
        assert client.post("/predict", json={"track": "W", "events": [event()]}).status_code == 200


def test_reload_incomplete_manifest_keeps_old(client: TestClient, artifact_dir: Path) -> None:
    run_dir = artifact_dir / RUN_BROKEN
    run_dir.mkdir()
    (run_dir / "manifest.json").write_text('{"run_id": "x", "contract_version": "0.9"}', encoding="utf-8")
    assert client.post("/reload", json={"run_id": RUN_BROKEN}).status_code == 422
    assert client.get("/health").json()["run_id"] == RUN_NEW


def test_startup_skips_broken_latest_run(artifact_dir: Path) -> None:
    write_run(artifact_dir, RUN_BROKEN)
    app = create_app(make_settings(artifact_dir), scorer_loader=_loader_failing_for(RUN_BROKEN))
    with TestClient(app) as client:
        assert client.get("/health").json()["run_id"] == RUN_NEW


def test_active_artifact_is_never_partial_during_reload(artifact_dir: Path) -> None:
    started = threading.Event()
    release = threading.Event()

    def slow_loader(run_dir: Path, track: str) -> FakeScorer:
        if run_dir.name == RUN_OLD and track == "L":
            started.set()
            release.wait(5)
        return FakeScorer(run_dir, track)

    store = ArtifactStore(artifact_dir, slow_loader)
    store.reload(RUN_NEW)
    worker = threading.Thread(target=store.reload, args=(RUN_OLD,))
    worker.start()
    assert started.wait(5)
    active = store.active
    assert active is not None and active.run_id == RUN_NEW and set(active.tracks) == {"W", "L"}
    release.set()
    worker.join(5)
    assert store.active is not None and store.active.run_id == RUN_OLD


def test_reload_without_run_id_picks_latest(artifact_dir: Path) -> None:
    store = ArtifactStore(artifact_dir, FakeScorer)
    assert store.reload(None).run_id == RUN_NEW


def test_reload_empty_dir_raises(tmp_path: Path) -> None:
    with pytest.raises(ApiError) as info:
        ArtifactStore(tmp_path, FakeScorer).reload(None)
    assert info.value.code == "ARTIFACT_INCOMPLETE"
