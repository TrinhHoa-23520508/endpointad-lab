"""Cấu hình ML Service đọc từ biến môi trường (ML_SERVICE_CONTRACT, NFR-SEC-002)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

MAX_BATCH_EVENTS = 500
LLM_TIMEOUT_SECONDS = 20.0
LLM_TEMPERATURE = 0.2
LLM_MAX_INPUT_TOKENS = 4000
LLM_MAX_OUTPUT_TOKENS = 1024
LLM_SUMMARY_MAX_WORDS = 120
PROMPT_VERSION = "v1"
SHAP_TOP_K = 5


@dataclass(frozen=True)
class LlmProviderConfig:
    provider: str
    model: str
    api_key: str = field(repr=False)

    @property
    def configured(self) -> bool:
        return bool(self.provider and self.api_key)


@dataclass(frozen=True)
class Settings:
    artifact_dir: Path
    active_run_id: str | None
    llm_primary: LlmProviderConfig
    llm_fallback: LlmProviderConfig

    @property
    def llm_chain(self) -> list[LlmProviderConfig]:
        return [cfg for cfg in (self.llm_primary, self.llm_fallback) if cfg.configured]


def _env(name: str) -> str:
    return os.environ.get(name, "").strip()


def load_settings() -> Settings:
    return Settings(
        artifact_dir=Path(_env("ARTIFACT_DIR") or "artifacts"),
        active_run_id=_env("ACTIVE_RUN_ID") or None,
        llm_primary=LlmProviderConfig(_env("LLM_PROVIDER").lower(), _env("LLM_MODEL"), _env("LLM_API_KEY")),
        llm_fallback=LlmProviderConfig(
            _env("LLM_FALLBACK_PROVIDER").lower(), _env("LLM_FALLBACK_MODEL"), _env("LLM_FALLBACK_API_KEY")
        ),
    )
