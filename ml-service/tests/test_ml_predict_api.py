from __future__ import annotations

from pathlib import Path

from app.main import create_app
from fastapi.testclient import TestClient
from mlsvc_fixtures import RUN_NEW, RUN_OLD, FakeScorer, event, make_settings, write_run


def test_health_reports_latest_run(client: TestClient) -> None:
    body = client.get("/health").json()
    assert body["status"] == "UP"
    assert body["run_id"] == RUN_NEW
    assert body["tracks"] == ["W", "L"]
    assert body["llm"] == {"provider": None, "configured": False}


def test_predict_happy_path(client: TestClient) -> None:
    events = [event("e1"), event("e2", command_line="rundll32 comsvcs.dll MiniDump lsass")]
    response = client.post("/predict", json={"track": "W", "events": events}, headers={"X-Trace-Id": "t-123"})
    assert response.status_code == 200
    assert response.headers["X-Trace-Id"] == "t-123"
    body = response.json()
    assert body["run_id"] == RUN_NEW
    assert body["tau_ens"] == 0.95
    assert [p["event_uid"] for p in body["predictions"]] == ["e1", "e2"]
    assert body["predictions"][1]["is_anomaly"] is True
    assert body["predictions"][0]["shap_top5"] == []


def test_predict_batch_over_500_is_input_invalid(client: TestClient) -> None:
    events = [event(f"e{i}") for i in range(501)]
    response = client.post("/predict", json={"track": "W", "events": events}, headers={"X-Trace-Id": "t-9"})
    assert response.status_code == 400
    body = response.json()
    assert body["code"] == "INPUT_INVALID"
    assert body["traceId"] == "t-9"


def test_predict_batch_of_500_is_accepted(client: TestClient) -> None:
    events = [event(f"e{i}") for i in range(500)]
    assert client.post("/predict", json={"track": "W", "events": events}).status_code == 200


def test_predict_missing_required_field_is_input_invalid(client: TestClient) -> None:
    bad = event()
    del bad["host_id"]
    response = client.post("/predict", json={"track": "W", "events": [bad]})
    assert response.status_code == 400
    assert "input" not in response.json()["details"][0]


def test_predict_bad_track_is_input_invalid(client: TestClient) -> None:
    assert client.post("/predict", json={"track": "X", "events": [event()]}).status_code == 400


def test_predict_bad_timestamp_is_input_invalid(client: TestClient) -> None:
    assert client.post("/predict", json={"track": "W", "events": [event(ts="yesterday")]}).status_code == 400


def test_predict_run_mismatch(client: TestClient) -> None:
    response = client.post("/predict", json={"track": "W", "run_id": RUN_OLD, "events": [event()]})
    assert response.status_code == 409
    assert response.json()["code"] == "RUN_MISMATCH"


def test_predict_without_artifact_is_model_not_available(tmp_path: Path) -> None:
    app = create_app(make_settings(tmp_path / "missing"), scorer_loader=FakeScorer)
    with TestClient(app) as client:
        assert client.get("/health").json()["artifact"] is None
        response = client.post("/predict", json={"track": "W", "events": [event()]})
    assert response.status_code == 422
    assert response.json()["code"] == "MODEL_NOT_AVAILABLE"


def test_predict_track_without_models_is_model_not_available(tmp_path: Path) -> None:
    write_run(tmp_path, RUN_NEW, tracks=("W",))
    app = create_app(make_settings(tmp_path), scorer_loader=FakeScorer)
    with TestClient(app) as client:
        response = client.post("/predict", json={"track": "L", "events": [event(os_family="linux")]})
    assert response.status_code == 422
    assert response.json()["code"] == "MODEL_NOT_AVAILABLE"


def test_active_run_id_env_selects_run(artifact_dir: Path) -> None:
    app = create_app(make_settings(artifact_dir, active_run_id=RUN_OLD), scorer_loader=FakeScorer)
    with TestClient(app) as client:
        assert client.get("/health").json()["run_id"] == RUN_OLD


def test_models_lists_registry_and_loaded(client: TestClient) -> None:
    body = client.get("/models").json()
    assert body["run_id"] == RUN_NEW
    assert body["contract_version"] == "1.0"
    assert body["synthetic"] is True
    assert body["loaded"] == {"W": ["iforest", "pca", "rf", "xgb"], "L": ["iforest", "pca"]}
    assert len(body["registry"]) == 2


def test_trace_id_generated_when_missing(client: TestClient) -> None:
    assert client.get("/health").headers["X-Trace-Id"]
