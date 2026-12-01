"""Điều phối diễn giải LLM: chuỗi nhà cung cấp, kiểm schema đầu ra, faithfulness (FR-XAI-003, FR-XAI-004)."""

from __future__ import annotations

import json
import logging
import re
import time
from collections.abc import Callable

import httpx
from pydantic import ValidationError

from app.config import LLM_SUMMARY_MAX_WORDS, LLM_TIMEOUT_SECONDS, Settings
from app.errors import ApiError, llm_output_invalid, llm_quota_exceeded, llm_unavailable
from app.llm.prompt import Prompt, build_prompt, top_shap
from app.llm.providers import (
    LlmProvider,
    ProviderQuotaExceeded,
    ProviderUnavailable,
    build_provider,
)
from app.schemas import ExplainRequest, ExplainResponse, LlmText, ShapItem

logger = logging.getLogger(__name__)

OUTPUT_ATTEMPTS = 2
_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


class LlmOutputInvalid(Exception):
    pass


def parse_llm_text(raw: str) -> LlmText:
    try:
        parsed = LlmText.model_validate(json.loads(_FENCE.sub("", raw.strip())))
    except (ValueError, ValidationError) as exc:
        raise LlmOutputInvalid(type(exc).__name__) from exc
    if len(parsed.summary.split()) > LLM_SUMMARY_MAX_WORDS:
        raise LlmOutputInvalid("summary_too_long")
    return parsed


def faithfulness(cited_features: list[str], shap: list[ShapItem]) -> float:
    """|cited ∩ top-5 SHAP| / |cited|; cited rỗng → 0 (FR-XAI-004). Chấp nhận trích bằng tên hoặc nhãn tiếng Việt."""
    cited = {c.strip().casefold() for c in cited_features if c.strip()}
    if not cited:
        return 0.0
    top_names: set[str] = set()
    for item in top_shap(shap):
        top_names.add(item.feature.casefold())
        if item.label_vi:
            top_names.add(item.label_vi.casefold())
    matched = {c for c in cited if c in top_names}
    return round(len(matched) / len(cited), 4)


class LlmExplainer:
    def __init__(
        self,
        providers: list[LlmProvider],
        transport: httpx.AsyncBaseTransport | None = None,
        clock: Callable[[], float] = time.perf_counter,
    ) -> None:
        self._providers = providers
        self._transport = transport
        self._clock = clock

    @classmethod
    def from_settings(cls, settings: Settings, transport: httpx.AsyncBaseTransport | None = None) -> LlmExplainer:
        providers = [p for p in (build_provider(cfg) for cfg in settings.llm_chain) if p is not None]
        return cls(providers, transport)

    @property
    def configured(self) -> bool:
        return bool(self._providers)

    async def explain(self, request: ExplainRequest) -> ExplainResponse:
        if not self._providers:
            raise llm_unavailable("Chưa cấu hình khóa LLM")
        prompt = build_prompt(request)
        started = self._clock()
        last_error: ApiError = llm_unavailable()
        async with httpx.AsyncClient(timeout=LLM_TIMEOUT_SECONDS, transport=self._transport) as client:
            for provider in self._providers:
                try:
                    llm_text, tokens = await self._complete_valid(client, provider, prompt)
                except ProviderQuotaExceeded as exc:
                    last_error = llm_quota_exceeded(exc.retry_after)
                    self._log_failure(provider, "quota_exceeded")
                    continue
                except ProviderUnavailable as exc:
                    last_error = llm_unavailable()
                    self._log_failure(provider, str(exc))
                    continue
                latency_ms = int((self._clock() - started) * 1000)
                logger.info(
                    "llm_explain_ok",
                    extra={"provider": provider.name, "llm_model": provider.model, "latency_ms": latency_ms},
                )
                return ExplainResponse(
                    llm_text=llm_text,
                    faithfulness=faithfulness(llm_text.cited_features, request.shap),
                    prompt_version=prompt.version,
                    llm_model=provider.model,
                    tokens=tokens,
                    latency_ms=latency_ms,
                )
        raise last_error

    async def _complete_valid(
        self, client: httpx.AsyncClient, provider: LlmProvider, prompt: Prompt
    ) -> tuple[LlmText, int]:
        tokens = 0
        for attempt in range(1, OUTPUT_ATTEMPTS + 1):
            completion = await provider.complete(client, prompt)
            tokens += completion.tokens
            try:
                return parse_llm_text(completion.text), tokens
            except LlmOutputInvalid as exc:
                self._log_failure(provider, f"output_invalid:{exc}", attempt)
        raise llm_output_invalid()

    @staticmethod
    def _log_failure(provider: LlmProvider, reason: str, attempt: int = 1) -> None:
        logger.warning(
            "llm_call_failed",
            extra={"provider": provider.name, "llm_model": provider.model, "reason": reason, "attempt": attempt},
        )
