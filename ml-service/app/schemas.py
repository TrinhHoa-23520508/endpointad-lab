"""Schema request/response theo ML_SERVICE_CONTRACT (JSON snake_case)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.config import MAX_BATCH_EVENTS

Track = Literal["W", "L"]


class EndpointEvent(BaseModel):
    model_config = ConfigDict(extra="ignore")

    event_uid: str = Field(min_length=1, max_length=128)
    ts: str
    host_id: str = Field(min_length=1, max_length=64)
    os_family: str = Field(min_length=1, max_length=16)
    log_channel: str = Field(min_length=1, max_length=32)
    event_code: str = Field(min_length=1, max_length=32)
    event_category: str | None = Field(default=None, max_length=32)
    user: str | None = Field(default=None, max_length=64)
    process_name: str | None = Field(default=None, max_length=512)
    parent_process_name: str | None = Field(default=None, max_length=512)
    command_line: str | None = Field(default=None, max_length=8192)
    target: str | None = Field(default=None, max_length=1024)
    outcome: str | None = Field(default=None, max_length=64)
    num_args: int | None = Field(default=None, ge=0, le=100_000)

    @field_validator("ts")
    @classmethod
    def _ts_is_iso8601(cls, value: str) -> str:
        try:
            datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("ts phải là ISO 8601") from exc
        return value


class PredictRequest(BaseModel):
    track: Track
    run_id: str | None = None
    events: list[EndpointEvent] = Field(min_length=1, max_length=MAX_BATCH_EVENTS)


class ReloadRequest(BaseModel):
    run_id: str | None = Field(default=None, max_length=128)


class AlertContext(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str | None = None
    scenario: str | None = None
    host_id: str | None = None
    severity: str | None = None
    max_score: float | None = None
    first_ts: str | None = None
    last_ts: str | None = None
    event_count: int | None = None


class ShapItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    feature: str
    label_vi: str | None = None
    value: float | None = None
    contribution: float


class AttackCandidate(BaseModel):
    model_config = ConfigDict(extra="ignore")

    technique_id: str
    name: str | None = None
    tactic: str | None = None
    confidence: str | None = None


class ExplainRequest(BaseModel):
    alert: AlertContext
    events: list[dict[str, Any]] = Field(default_factory=list, max_length=MAX_BATCH_EVENTS)
    shap: list[ShapItem] = Field(default_factory=list, max_length=100)
    candidates: list[AttackCandidate] = Field(default_factory=list, max_length=20)


class LlmText(BaseModel):
    summary: str
    reasons: list[str]
    suggested_actions: list[str]
    cited_features: list[str]


class ExplainResponse(BaseModel):
    llm_text: LlmText
    faithfulness: float
    prompt_version: str
    llm_model: str
    tokens: int
    latency_ms: int
