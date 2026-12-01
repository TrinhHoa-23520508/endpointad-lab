"""Lỗi theo SRS Mục 3.18, trả về dạng Problem Details {code,status,message,details,traceId}."""

from __future__ import annotations

from typing import Any


class ApiError(Exception):
    def __init__(
        self,
        code: str,
        status: int,
        message: str,
        details: list[Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.status = status
        self.message = message
        self.details = details or []
        self.headers = headers or {}


def input_invalid(message: str, details: list[Any] | None = None) -> ApiError:
    return ApiError("INPUT_INVALID", 400, message, details)


def model_not_available(track: str) -> ApiError:
    return ApiError("MODEL_NOT_AVAILABLE", 422, f"Không có mô hình cho track {track}")


def run_mismatch(requested: str, active: str | None) -> ApiError:
    return ApiError("RUN_MISMATCH", 409, f"run_id {requested} khác artifact đang hoạt động {active}")


def artifact_incomplete(message: str) -> ApiError:
    return ApiError("ARTIFACT_INCOMPLETE", 422, message)


def llm_unavailable(message: str = "LLM không khả dụng") -> ApiError:
    return ApiError("LLM_UNAVAILABLE", 503, message)


def llm_quota_exceeded(retry_after: str | None) -> ApiError:
    headers = {"Retry-After": retry_after} if retry_after else {}
    return ApiError("LLM_QUOTA_EXCEEDED", 429, "Vượt hạn mức nhà cung cấp LLM", headers=headers)


def llm_output_invalid() -> ApiError:
    return ApiError("LLM_OUTPUT_INVALID", 502, "Đầu ra LLM sai JSON schema (đã thử lại 1 lần)")
