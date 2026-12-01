"""FR-ING-003: điểm trực tuyến mô hình bảng khớp predictions/*.parquet (seed 42) sai số < 1e-6."""

from __future__ import annotations

import pytest
from app.artifact_store import default_scorer_loader
from app.main import create_app
from artifact_events import find_mismatches, latest_run_dir, load_events, scenarios
from fastapi.testclient import TestClient
from mlsvc_fixtures import make_settings

pytest.importorskip("pandas")
RUN_DIR = latest_run_dir()
pytestmark = pytest.mark.skipif(RUN_DIR is None, reason="chưa có artifact trong artifacts/ (python -m pipeline.demo)")


@pytest.mark.parametrize("scenario", scenarios(RUN_DIR))
def test_online_scores_match_predictions_parquet(scenario: str) -> None:
    count_delta, mismatches = find_mismatches(RUN_DIR, scenario, default_scorer_loader)
    assert count_delta == 0
    assert not mismatches, f"{len(mismatches)} lệch, ví dụ {mismatches[:3]}"


def test_predict_endpoint_with_real_artifact() -> None:
    track, events = load_events(RUN_DIR, scenarios(RUN_DIR)[0])
    app = create_app(make_settings(RUN_DIR.parent, active_run_id=RUN_DIR.name))
    with TestClient(app) as client:
        response = client.post("/predict", json={"track": track, "events": events[:100]})
        models = client.get("/models").json()
    assert response.status_code == 200, response.text
    body = response.json()
    assert len(body["predictions"]) == 100
    for prediction in body["predictions"]:
        assert 0.0 <= prediction["ensemble"] <= 1.0
        assert prediction["is_anomaly"] or prediction["shap_top5"] == []
    assert models["run_id"] == RUN_DIR.name
