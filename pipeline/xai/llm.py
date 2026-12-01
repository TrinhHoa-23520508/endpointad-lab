"""FR-XAI-003/004: precompute diễn giải top-N cảnh báo mỗi kịch bản; không có khóa → bản mẫu `template`.

LLM chỉ diễn giải (BR-09). Khóa chỉ đọc từ env, không bao giờ ghi log (BR-13).
"""

from __future__ import annotations

import json
import logging
import os
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

log = logging.getLogger(__name__)

PROMPT_VERSION = "v1"
TEMPLATE_MODEL = "template"
TEMPERATURE = 0.2
TIMEOUT_SECONDS = 20.0
SUMMARY_MAX_WORDS = 120
FAITHFULNESS_MIN = 0.6
PROMPT_EVENT_FIELDS = (
    "ts",
    "os_family",
    "log_channel",
    "event_category",
    "event_code",
    "user",
    "process_name",
    "parent_process_name",
    "command_line",
    "target",
    "outcome",
    "num_args",
)
OPENAI_COMPATIBLE_URLS = {
    "groq": "https://api.groq.com/openai/v1/chat/completions",
    "openrouter": "https://openrouter.ai/api/v1/chat/completions",
}
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


class LlmOutputInvalid(ValueError):
    pass


@dataclass(frozen=True)
class AlertCluster:
    scenario: str
    host_id: str
    event_uid: str
    first_ts: pd.Timestamp
    last_ts: pd.Timestamp
    max_score: float
    event_count: int
    row: int


def cluster_alerts(frame: pd.DataFrame, ens: np.ndarray, tau: float, gap_seconds: int) -> list[AlertCluster]:
    """Gom sự kiện vượt τens theo host, khoảng cách ≤ gap_seconds; đại diện = sự kiện điểm cao nhất."""
    hits = frame.assign(_score=ens, _row=np.arange(len(frame)))[ens >= tau]
    clusters: list[AlertCluster] = []
    for host, group in hits.sort_values(["host_id", "ts", "event_uid"], kind="mergesort").groupby("host_id", sort=True):
        gaps = group["ts"].diff().dt.total_seconds().fillna(0.0)
        cluster_id = (gaps > gap_seconds).cumsum()
        for _, part in group.groupby(cluster_id, sort=True):
            best = part.sort_values(["_score", "event_uid"], ascending=[False, True], kind="mergesort").iloc[0]
            clusters.append(
                AlertCluster(
                    scenario=str(best["scenario"]),
                    host_id=str(host),
                    event_uid=str(best["event_uid"]),
                    first_ts=part["ts"].min(),
                    last_ts=part["ts"].max(),
                    max_score=float(best["_score"]),
                    event_count=len(part),
                    row=int(best["_row"]),
                )
            )
    return sorted(clusters, key=lambda c: (-c.max_score, c.event_uid))


def faithfulness(cited: Sequence[str], shap_features: Sequence[str]) -> float:
    """|cited ∩ top-5 SHAP| / |cited|; cited rỗng → 0."""
    cited_set = set(cited)
    if not cited_set:
        return 0.0
    return len(cited_set & set(shap_features)) / len(cited_set)


def validate_llm_text(data: Any) -> dict[str, Any]:
    if not isinstance(data, Mapping):
        raise LlmOutputInvalid("đầu ra không phải object JSON")
    summary = data.get("summary")
    if not isinstance(summary, str) or not summary.strip() or len(summary.split()) > SUMMARY_MAX_WORDS:
        raise LlmOutputInvalid("summary thiếu hoặc > 120 từ")
    out: dict[str, Any] = {"summary": summary.strip()}
    for key in ("reasons", "suggested_actions", "cited_features"):
        value = data.get(key)
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise LlmOutputInvalid(f"{key} phải là mảng chuỗi")
        out[key] = list(value)
    return out


def template_text(
    alert: AlertCluster,
    event: Mapping[str, Any],
    shap_top: Sequence[Mapping[str, Any]],
    candidates: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """Bản diễn giải mẫu xác định từ SHAP + technique (đánh dấu llm_model = template)."""
    proc = event.get("process_name") or "không rõ"
    parent = event.get("parent_process_name") or "không rõ"
    summary = (
        f"[Bản mẫu tự động] Máy {alert.host_id} có {alert.event_count} sự kiện vượt ngưỡng, điểm ensemble cao nhất "
        f"{alert.max_score:.3f}. Sự kiện tiêu biểu: tiến trình {proc} (cha {parent}), "
        f"mã sự kiện {event.get('event_code')}."
    )
    pushing = [s for s in shap_top if float(s["contribution"]) > 0][:3]
    reasons = [
        f"{s['label_vi']} = {float(s['value']):.3g} làm tăng điểm bất thường "
        f"(đóng góp {float(s['contribution']):+.3f})."
        for s in pushing
    ]
    reasons += [
        f"Khớp kỹ thuật ATT&CK {c['technique_id']} – {c['name']} (độ tin cậy {c['confidence']})." for c in candidates
    ]
    actions = [
        f"Kiểm tra tiến trình {proc} và tiến trình cha {parent} trên máy {alert.host_id}.",
        "Đối chiếu dòng lệnh và đích với hoạt động quản trị hợp lệ; cô lập máy nếu xác nhận độc hại.",
    ]
    if candidates:
        actions.append(f"Tra cứu hướng phát hiện/giảm thiểu của {candidates[0]['technique_id']} trên attack.mitre.org.")
    return {
        "summary": summary,
        "reasons": reasons or ["Điểm ensemble vượt ngưỡng τens; không có đặc trưng SHAP đóng góp dương nổi bật."],
        "suggested_actions": actions,
        "cited_features": [str(s["feature"]) for s in pushing],
    }


def build_prompt(
    alert: AlertCluster,
    events: Sequence[Mapping[str, Any]],
    shap_top: Sequence[Mapping[str, Any]],
    candidates: Sequence[Mapping[str, Any]],
) -> str:
    payload = {
        "alert": {
            "scenario": alert.scenario,
            "host_id": alert.host_id,
            "max_score": round(alert.max_score, 4),
            "first_ts": _iso(alert.first_ts),
            "last_ts": _iso(alert.last_ts),
            "event_count": alert.event_count,
        },
        "events": [{k: _jsonable(e.get(k)) for k in PROMPT_EVENT_FIELDS} for e in events[:10]],
        "shap_top5": list(shap_top),
        "attack_candidates": list(candidates),
    }
    return (
        "Bạn là trợ lý phân tích SOC. Hãy diễn giải bằng tiếng Việt vì sao cảnh báo sau bất thường, "
        "chỉ dựa trên dữ liệu cho sẵn (điểm là xếp hạng tương đối, không phải xác suất). "
        "Trả về DUY NHẤT một JSON object có khóa: "
        '"summary" (≤ 120 từ), "reasons" (mảng chuỗi), "suggested_actions" (mảng chuỗi), '
        '"cited_features" (mảng tên đặc trưng lấy đúng từ trường "feature" của shap_top5).\n'
        f"Dữ liệu: {json.dumps(payload, ensure_ascii=False)}"
    )


def _iso(ts: Any) -> str:
    return pd.Timestamp(ts).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def _jsonable(value: Any) -> Any:
    if isinstance(value, pd.Timestamp):
        return _iso(value)
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return None
    if isinstance(value, np.generic):
        return value.item()
    return value


@dataclass(frozen=True)
class LlmSettings:
    provider: str
    model: str
    api_key: str

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> LlmSettings | None:
        env = os.environ if env is None else env
        provider, model, key = env.get("LLM_PROVIDER", ""), env.get("LLM_MODEL", ""), env.get("LLM_API_KEY", "")
        if provider not in ("gemini", *OPENAI_COMPATIBLE_URLS) or not model or not key:
            return None
        return cls(provider, model, key)

    def __repr__(self) -> str:
        return f"LlmSettings(provider={self.provider!r}, model={self.model!r}, api_key=***)"


class HttpLlmClient:
    """Gọi LLM qua HTTP thuần (httpx); thử lại ≤ 1 lần; sai schema → LlmOutputInvalid."""

    def __init__(self, settings: LlmSettings) -> None:
        self.settings = settings

    def explain(self, prompt: str) -> tuple[dict[str, Any], int, int]:
        last_error: Exception | None = None
        for _ in range(2):
            start = time.perf_counter()
            try:
                text, tokens = self._call(prompt)
                data = validate_llm_text(json.loads(_strip_fence(text)))
                return data, tokens, int((time.perf_counter() - start) * 1000)
            except Exception as exc:  # mạng/HTTP/schema: chỉ log tên lỗi, không log khóa hay prompt
                last_error = exc
                log.warning("LLM %s lỗi: %s", self.settings.provider, type(exc).__name__)
        raise LlmOutputInvalid(str(last_error))

    def _call(self, prompt: str) -> tuple[str, int]:
        import httpx

        s = self.settings
        if s.provider == "gemini":
            body = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": TEMPERATURE, "responseMimeType": "application/json"},
            }
            resp = httpx.post(
                GEMINI_URL.format(model=s.model),
                json=body,
                headers={"x-goog-api-key": s.api_key},
                timeout=TIMEOUT_SECONDS,
            )
            resp.raise_for_status()
            data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            return text, int(data.get("usageMetadata", {}).get("totalTokenCount", 0))
        body = {
            "model": s.model,
            "temperature": TEMPERATURE,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "user", "content": prompt}],
        }
        resp = httpx.post(
            OPENAI_COMPATIBLE_URLS[s.provider],
            json=body,
            headers={"Authorization": f"Bearer {s.api_key}"},
            timeout=TIMEOUT_SECONDS,
        )
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"], int(data.get("usage", {}).get("total_tokens", 0))


def _strip_fence(text: str) -> str:
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = stripped.strip("`")
        stripped = stripped[stripped.find("{") :]
    return stripped


def explanation_record(
    alert: AlertCluster,
    rank: int,
    events: Sequence[Mapping[str, Any]],
    shap_top: Sequence[Mapping[str, Any]],
    candidates: Sequence[Mapping[str, Any]],
    client: HttpLlmClient | None,
) -> dict[str, Any]:
    llm_text, model, tokens, latency = None, TEMPLATE_MODEL, 0, 0
    if client is not None:
        try:
            llm_text, tokens, latency = client.explain(build_prompt(alert, events, shap_top, candidates))
            model = client.settings.model
        except LlmOutputInvalid:
            log.warning("LLM không dùng được cho %s – dùng bản mẫu", alert.event_uid)
    if llm_text is None:
        llm_text = template_text(alert, events[0], shap_top, candidates)
    return {
        "scenario": alert.scenario,
        "event_uid": alert.event_uid,
        "host_id": alert.host_id,
        "first_ts": _iso(alert.first_ts),
        "rank": rank,
        "llm_text": llm_text,
        "faithfulness": faithfulness(llm_text["cited_features"], [s["feature"] for s in shap_top]),
        "prompt_version": PROMPT_VERSION,
        "llm_model": model,
        "tokens": tokens,
        "latency_ms": latency,
    }
