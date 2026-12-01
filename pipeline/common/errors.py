"""Lỗi pipeline mang mã SRS 3.18; CLI in mã + hướng dẫn và thoát mã khác 0."""

from __future__ import annotations

CONFIG_INVALID = "CONFIG_INVALID"
DATA_SOURCE_MISSING = "DATA_SOURCE_MISSING"
DATA_SCHEMA_MISMATCH = "DATA_SCHEMA_MISMATCH"
SPLIT_INFEASIBLE = "SPLIT_INFEASIBLE"
INJECTION_TECHNIQUE_SEEN = "INJECTION_TECHNIQUE_SEEN"
FEATURE_FORBIDDEN = "FEATURE_FORBIDDEN"
ARTIFACT_INCOMPLETE = "ARTIFACT_INCOMPLETE"

EXIT_CODES: dict[str, int] = {
    CONFIG_INVALID: 2,
    DATA_SOURCE_MISSING: 3,
    DATA_SCHEMA_MISMATCH: 4,
    SPLIT_INFEASIBLE: 5,
    INJECTION_TECHNIQUE_SEEN: 6,
    FEATURE_FORBIDDEN: 7,
    ARTIFACT_INCOMPLETE: 8,
}


class PipelineError(Exception):
    """Lỗi có mã; `hint` là hướng sửa in cho người chạy."""

    def __init__(self, code: str, message: str, hint: str = "") -> None:
        super().__init__(f"[{code}] {message}")
        self.code = code
        self.message = message
        self.hint = hint

    @property
    def exit_code(self) -> int:
        return EXIT_CODES.get(self.code, 1)
