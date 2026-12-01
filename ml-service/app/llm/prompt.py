"""Prompt v1 tiếng Việt cho diễn giải cảnh báo (FR-XAI-003). Chỉ đưa trường đã ẩn danh, không nhãn thật."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from app.config import LLM_MAX_INPUT_TOKENS, LLM_SUMMARY_MAX_WORDS, PROMPT_VERSION, SHAP_TOP_K
from app.schemas import ExplainRequest, ShapItem

# Ước lượng thận trọng cho tiếng Việt có dấu: ~3 ký tự/token.
CHARS_PER_TOKEN = 3
MAX_PROMPT_CHARS = LLM_MAX_INPUT_TOKENS * CHARS_PER_TOKEN
COMMAND_LINE_MAX_CHARS = 400
COMMAND_LINE_MIN_CHARS = 80

ALLOWED_EVENT_FIELDS: tuple[str, ...] = (
    "ts",
    "host_id",
    "os_family",
    "log_channel",
    "event_code",
    "event_category",
    "user",
    "process_name",
    "parent_process_name",
    "command_line",
    "target",
    "outcome",
    "num_args",
)

SYSTEM_PROMPT_V1 = f"""Bạn là chuyên viên phân tích SOC. Nhiệm vụ: diễn giải bằng tiếng Việt vì sao cảnh báo \
bất thường trên endpoint dưới đây đáng chú ý. Bạn KHÔNG quyết định nhãn; chỉ giải thích dựa trên dữ liệu được cung cấp.
Quy tắc:
- Chỉ dựa trên các sự kiện (đã ẩn danh), top-{SHAP_TOP_K} đặc trưng SHAP, technique ATT&CK ứng viên và điểm số.
- Không bịa thông tin không có trong đầu vào.
- "cited_features" chỉ gồm tên đặc trưng (trường "feature") lấy từ danh sách SHAP mà bạn dùng để lập luận.
- "summary" tối đa {LLM_SUMMARY_MAX_WORDS} từ.
Chỉ trả về MỘT đối tượng JSON hợp lệ, không markdown, đúng schema:
{{"summary": "string", "reasons": ["string"], "suggested_actions": ["string"], "cited_features": ["string"]}}"""


@dataclass(frozen=True)
class Prompt:
    version: str
    system: str
    user: str

    @property
    def approx_tokens(self) -> int:
        return (len(self.system) + len(self.user)) // CHARS_PER_TOKEN + 1


def top_shap(shap: list[ShapItem]) -> list[ShapItem]:
    return sorted(shap, key=lambda item: abs(item.contribution), reverse=True)[:SHAP_TOP_K]


def _sanitize_event(event: dict[str, Any], command_line_max: int) -> dict[str, Any]:
    clean = {key: event.get(key) for key in ALLOWED_EVENT_FIELDS if event.get(key) is not None}
    command_line = clean.get("command_line")
    if isinstance(command_line, str) and len(command_line) > command_line_max:
        clean["command_line"] = command_line[:command_line_max] + "…"
    return clean


def _user_payload(request: ExplainRequest, events: list[dict[str, Any]]) -> str:
    payload = {
        "canh_bao": request.alert.model_dump(exclude_none=True, exclude={"id"}),
        "top_shap": [item.model_dump(exclude_none=True) for item in top_shap(request.shap)],
        "technique_ung_vien": [c.model_dump(exclude_none=True) for c in request.candidates],
        "su_kien": events,
    }
    return "Dữ liệu cảnh báo (JSON):\n" + json.dumps(payload, ensure_ascii=False, default=str)


def build_prompt(request: ExplainRequest) -> Prompt:
    """Cắt bớt sự kiện/command_line cho tới khi ước lượng ≤ LLM_MAX_INPUT_TOKENS."""
    budget = MAX_PROMPT_CHARS - len(SYSTEM_PROMPT_V1)
    command_line_max = COMMAND_LINE_MAX_CHARS
    events = [_sanitize_event(e, command_line_max) for e in request.events]
    user = _user_payload(request, events)
    while len(user) > budget and len(events) > 1:
        events.pop()
        user = _user_payload(request, events)
    if len(user) > budget:
        command_line_max = COMMAND_LINE_MIN_CHARS
        events = [_sanitize_event(e, command_line_max) for e in request.events[: len(events)]]
        user = _user_payload(request, events)[:budget]
    return Prompt(PROMPT_VERSION, SYSTEM_PROMPT_V1, user)
