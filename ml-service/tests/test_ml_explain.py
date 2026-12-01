from __future__ import annotations

import json
import logging
from pathlib import Path

import httpx
import pytest
from app.config import LlmProviderConfig, Settings
from app.llm.prompt import MAX_PROMPT_CHARS, build_prompt
from app.llm.service import LlmExplainer, faithfulness
from app.main import create_app
from app.observability import JsonFormatter
from app.schemas import ExplainRequest, ShapItem
from fastapi.testclient import TestClient
from mlsvc_fixtures import FakeScorer, event, make_settings

SECRET = "sk-test-SECRET-should-never-leak-123"
VALID_TEXT = {
    "summary": "Tiến trình powershell được winword sinh ra với dòng lệnh bất thường.",
    "reasons": ["Cặp cha-con hiếm"],
    "suggested_actions": ["Cô lập máy"],
    "cited_features": ["cmd_tfidf_enc", "parent_child_rarity", "made_up_feature"],
}
SHAP = [
    {"feature": "cmd_tfidf_enc", "label_vi": "Mã hóa dòng lệnh", "value": 1.0, "contribution": 0.31},
    {"feature": "parent_child_rarity", "label_vi": "Độ hiếm cha-con", "value": 7.2, "contribution": -0.2},
    {"feature": "num_args", "label_vi": "Số đối số", "value": 5, "contribution": 0.1},
]


def explain_body(**overrides) -> dict:
    raw = event(raw_message="RAW SECRET LOG LINE", label=1, attack_technique="T1003.001")
    body = {
        "alert": {"id": "a-1", "scenario": "T1", "host_id": "h_0a1b2c3d", "severity": "CRITICAL", "max_score": 0.97},
        "events": [raw],
        "shap": SHAP,
        "candidates": [{"technique_id": "T1003.001", "name": "LSASS Memory", "tactic": "Credential Access"}],
    }
    body.update(overrides)
    return body


def gemini_response(text: str, tokens: int = 812) -> httpx.Response:
    return httpx.Response(
        200,
        json={"candidates": [{"content": {"parts": [{"text": text}]}}], "usageMetadata": {"totalTokenCount": tokens}},
    )


def settings_with(tmp_path: Path, primary: LlmProviderConfig, fallback: LlmProviderConfig | None = None) -> Settings:
    return Settings(tmp_path, None, primary, fallback or LlmProviderConfig("", "", ""))


def client_for(tmp_path: Path, handler, primary=None, fallback=None) -> TestClient:
    settings = settings_with(tmp_path, primary or LlmProviderConfig("gemini", "gemini-test", SECRET), fallback)
    explainer = LlmExplainer.from_settings(settings, transport=httpx.MockTransport(handler))
    return TestClient(create_app(settings, scorer_loader=FakeScorer, explainer=explainer))


class Recorder:
    def __init__(self, *responses) -> None:
        self.responses = list(responses)
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def test_explain_success_gemini(tmp_path: Path) -> None:
    recorder = Recorder(gemini_response(json.dumps(VALID_TEXT)))
    with client_for(tmp_path, recorder) as client:
        response = client.post("/explain", json=explain_body())
    assert response.status_code == 200
    body = response.json()
    assert body["llm_text"]["summary"] == VALID_TEXT["summary"]
    assert body["prompt_version"] == "v1"
    assert body["llm_model"] == "gemini-test"
    assert body["tokens"] == 812
    assert body["faithfulness"] == pytest.approx(2 / 3, abs=1e-4)
    sent = recorder.requests[0]
    assert sent.headers["x-goog-api-key"] == SECRET
    assert SECRET not in str(sent.url)
    payload = json.loads(sent.content)
    assert payload["generationConfig"]["temperature"] == 0.2
    prompt_text = json.dumps(payload, ensure_ascii=False)
    assert "RAW SECRET LOG LINE" not in prompt_text
    assert "attack_technique" not in prompt_text.split("technique_ung_vien")[1]
    assert SECRET not in response.text


def test_explain_groq_openai_compatible(tmp_path: Path) -> None:
    completion = {"choices": [{"message": {"content": json.dumps(VALID_TEXT)}}], "usage": {"total_tokens": 99}}
    recorder = Recorder(httpx.Response(200, json=completion))
    with client_for(tmp_path, recorder, primary=LlmProviderConfig("groq", "", SECRET)) as client:
        body = client.post("/explain", json=explain_body()).json()
    assert body["llm_model"] == "llama-3.3-70b-versatile"
    assert recorder.requests[0].url.host == "api.groq.com"
    assert recorder.requests[0].headers["Authorization"] == f"Bearer {SECRET}"
    assert json.loads(recorder.requests[0].content)["temperature"] == 0.2


def test_explain_without_key_is_unavailable(tmp_path: Path) -> None:
    app = create_app(make_settings(tmp_path), scorer_loader=FakeScorer)
    with TestClient(app) as client:
        response = client.post("/explain", json=explain_body())
    assert response.status_code == 503
    assert response.json()["code"] == "LLM_UNAVAILABLE"


def test_explain_timeout_is_unavailable(tmp_path: Path) -> None:
    recorder = Recorder(httpx.ReadTimeout("timed out"))
    with client_for(tmp_path, recorder) as client:
        response = client.post("/explain", json=explain_body())
    assert response.status_code == 503
    assert response.json()["code"] == "LLM_UNAVAILABLE"


def test_explain_quota_passes_retry_after(tmp_path: Path) -> None:
    recorder = Recorder(httpx.Response(429, headers={"Retry-After": "37"}, json={"error": "quota"}))
    with client_for(tmp_path, recorder) as client:
        response = client.post("/explain", json=explain_body())
    assert response.status_code == 429
    assert response.json()["code"] == "LLM_QUOTA_EXCEEDED"
    assert response.headers["Retry-After"] == "37"


def test_explain_invalid_then_valid_retries_once(tmp_path: Path) -> None:
    recorder = Recorder(gemini_response("not json"), gemini_response("```json\n" + json.dumps(VALID_TEXT) + "\n```"))
    with client_for(tmp_path, recorder) as client:
        response = client.post("/explain", json=explain_body())
    assert response.status_code == 200
    assert len(recorder.requests) == 2


def test_explain_invalid_twice_is_output_invalid(tmp_path: Path) -> None:
    too_long = dict(VALID_TEXT, summary="từ " * 121)
    recorder = Recorder(gemini_response('{"summary": 1}'), gemini_response(json.dumps(too_long)))
    with client_for(tmp_path, recorder) as client:
        response = client.post("/explain", json=explain_body())
    assert response.status_code == 502
    assert response.json()["code"] == "LLM_OUTPUT_INVALID"
    assert len(recorder.requests) == 2


def test_explain_falls_back_to_second_provider(tmp_path: Path) -> None:
    completion = {"choices": [{"message": {"content": json.dumps(VALID_TEXT)}}]}
    recorder = Recorder(httpx.Response(500), httpx.Response(200, json=completion))
    fallback = LlmProviderConfig("openrouter", "free-model", "other-key")
    with client_for(tmp_path, recorder, fallback=fallback) as client:
        body = client.post("/explain", json=explain_body()).json()
    assert body["llm_model"] == "free-model"
    assert recorder.requests[1].url.host == "openrouter.ai"


def test_no_key_leak_in_logs(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    recorder = Recorder(httpx.Response(401, json={"error": f"bad key {SECRET}"}), gemini_response("bad"))
    with client_for(tmp_path, recorder) as client:
        response = client.post("/explain", json=explain_body())
    formatter = JsonFormatter()
    rendered = "\n".join(formatter.format(record) for record in caplog.records)
    assert SECRET not in rendered
    assert "RAW SECRET LOG LINE" not in rendered
    assert SECRET not in response.text
    assert SECRET not in repr(make_settings(tmp_path, api_key=SECRET))


def test_faithfulness_rules() -> None:
    shap = [ShapItem(**item) for item in SHAP]
    assert faithfulness([], shap) == 0.0
    assert faithfulness(["cmd_tfidf_enc", "num_args"], shap) == 1.0
    assert faithfulness(["Mã hóa dòng lệnh", "khác"], shap) == 0.5
    assert faithfulness(["x"], shap) == 0.0


def test_faithfulness_only_counts_top5() -> None:
    shap = [ShapItem(feature=f"f{i}", contribution=1.0 / (i + 1)) for i in range(8)]
    assert faithfulness(["f0", "f6"], shap) == 0.5


def test_prompt_within_token_budget() -> None:
    events = [event(f"e{i}", command_line="A" * 5000) for i in range(300)]
    prompt = build_prompt(ExplainRequest.model_validate(explain_body(events=events)))
    assert len(prompt.system) + len(prompt.user) <= MAX_PROMPT_CHARS
    assert prompt.approx_tokens <= 4001
    assert "AAAA" * 200 not in prompt.user
