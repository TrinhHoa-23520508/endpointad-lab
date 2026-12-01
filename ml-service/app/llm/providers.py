"""Bộ chuyển đổi nhà cung cấp LLM qua httpx: gemini (generateContent), groq/openrouter (OpenAI-compatible)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

import httpx

from app.config import LLM_MAX_OUTPUT_TOKENS, LLM_TEMPERATURE, LlmProviderConfig
from app.llm.prompt import CHARS_PER_TOKEN, Prompt

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
OPENAI_COMPATIBLE_URLS = {
    "groq": "https://api.groq.com/openai/v1/chat/completions",
    "openrouter": "https://openrouter.ai/api/v1/chat/completions",
}
DEFAULT_MODELS = {
    "gemini": "gemini-2.0-flash",
    "groq": "llama-3.3-70b-versatile",
    "openrouter": "meta-llama/llama-3.3-70b-instruct:free",
}
SUPPORTED_PROVIDERS = frozenset(DEFAULT_MODELS)


class ProviderUnavailable(Exception):
    """Lỗi mạng, timeout, 5xx/4xx (trừ 429) hoặc phản hồi không đọc được."""


class ProviderQuotaExceeded(Exception):
    def __init__(self, retry_after: str | None) -> None:
        super().__init__("quota exceeded")
        self.retry_after = retry_after


@dataclass(frozen=True)
class Completion:
    text: str
    tokens: int
    model: str


class LlmProvider(Protocol):
    name: str
    model: str

    async def complete(self, client: httpx.AsyncClient, prompt: Prompt) -> Completion: ...


def _approx_tokens(prompt: Prompt, text: str) -> int:
    return prompt.approx_tokens + len(text) // CHARS_PER_TOKEN


async def _post_json(client: httpx.AsyncClient, url: str, headers: dict[str, str], body: dict[str, Any]) -> Any:
    try:
        response = await client.post(url, headers=headers, json=body)
    except httpx.TimeoutException as exc:
        raise ProviderUnavailable("timeout") from exc
    except httpx.HTTPError as exc:
        raise ProviderUnavailable(type(exc).__name__) from exc
    if response.status_code == 429:
        raise ProviderQuotaExceeded(response.headers.get("Retry-After"))
    if response.status_code >= 400:
        raise ProviderUnavailable(f"http_{response.status_code}")
    try:
        return response.json()
    except ValueError as exc:
        raise ProviderUnavailable("invalid_json_envelope") from exc


@dataclass(frozen=True)
class GeminiProvider:
    model: str
    api_key: str
    name: str = "gemini"

    async def complete(self, client: httpx.AsyncClient, prompt: Prompt) -> Completion:
        body = {
            "systemInstruction": {"parts": [{"text": prompt.system}]},
            "contents": [{"role": "user", "parts": [{"text": prompt.user}]}],
            "generationConfig": {
                "temperature": LLM_TEMPERATURE,
                "maxOutputTokens": LLM_MAX_OUTPUT_TOKENS,
                "responseMimeType": "application/json",
            },
        }
        # Khóa đặt trong header, không trong query string, để không lọt vào log URL.
        headers = {"x-goog-api-key": self.api_key}
        data = await _post_json(client, GEMINI_URL.format(model=self.model), headers, body)
        try:
            parts = data["candidates"][0]["content"]["parts"]
            text = "".join(part.get("text", "") for part in parts)
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderUnavailable("unexpected_response_shape") from exc
        tokens = (data.get("usageMetadata") or {}).get("totalTokenCount") or _approx_tokens(prompt, text)
        return Completion(text, int(tokens), self.model)


@dataclass(frozen=True)
class OpenAICompatibleProvider:
    name: str
    model: str
    api_key: str

    async def complete(self, client: httpx.AsyncClient, prompt: Prompt) -> Completion:
        body = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": prompt.system},
                {"role": "user", "content": prompt.user},
            ],
            "temperature": LLM_TEMPERATURE,
            "max_tokens": LLM_MAX_OUTPUT_TOKENS,
            "response_format": {"type": "json_object"},
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        data = await _post_json(client, OPENAI_COMPATIBLE_URLS[self.name], headers, body)
        try:
            text = data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderUnavailable("unexpected_response_shape") from exc
        tokens = (data.get("usage") or {}).get("total_tokens") or _approx_tokens(prompt, text)
        return Completion(text, int(tokens), self.model)


def build_provider(config: LlmProviderConfig) -> LlmProvider | None:
    if config.provider not in SUPPORTED_PROVIDERS or not config.api_key:
        return None
    model = config.model or DEFAULT_MODELS[config.provider]
    if config.provider == "gemini":
        return GeminiProvider(model, config.api_key)
    return OpenAICompatibleProvider(config.provider, model, config.api_key)
