"""FR-XAI-002/003/004: ưu tiên ứng viên ATT&CK, lọc catalog, luật nháp, faithfulness, schema LLM."""

from __future__ import annotations

import pytest

from pipeline.xai.attack import AttackMapper, parse_rules
from pipeline.xai.llm import LlmOutputInvalid, LlmSettings, faithfulness, validate_llm_text

CATALOG = [
    {"technique_id": t, "name": t, "tactic": "x"} for t in ("T1003.001", "T1210", "T1550.002", "T1550.003", "T1059.001")
]
RULES = {
    "status": "draft",
    "rules": [
        {
            "id": "r1",
            "technique_id": "T1003.001",
            "match": {"event_code": {"equals": "10"}, "target": {"contains": "lsass.exe"}},
        },
        {"id": "r2", "technique_id": "T9999", "match": {"event_code": {"in": ["10"]}}},
    ],
}


def test_draft_rules_need_flag() -> None:
    assert parse_rules(RULES) == []
    assert len(parse_rules(RULES, include_draft=True)) == 2


def test_priority_injected_then_lmd_then_rule_and_catalog_filter() -> None:
    mapper = AttackMapper(parse_rules(RULES, include_draft=True), CATALOG)
    event = {
        "event_code": "10",
        "target": "C:\\Windows\\lsass.exe",
        "label_class": "EoHT",
        "label_source": "injected",
        "attack_technique": "T1059.001",
    }
    assert [(c["technique_id"], c["confidence"], c["source"]) for c in mapper.candidates(event)] == [
        ("T1059.001", "HIGH", "injected"),
        ("T1550.002", "MEDIUM", "lmd_label"),
        ("T1550.003", "MEDIUM", "lmd_label"),
    ]
    assert [c["technique_id"] for c in mapper.candidates({"event_code": "10", "target": "LSASS.EXE"})] == ["T1003.001"]
    assert mapper.candidates({"event_code": "1"}) == []


def test_faithfulness() -> None:
    assert faithfulness([], ["a"]) == 0.0
    assert faithfulness(["a", "b"], ["a", "c"]) == 0.5


def test_llm_schema_validation_rejects_long_summary() -> None:
    ok = {"summary": "ngắn", "reasons": [], "suggested_actions": [], "cited_features": []}
    assert validate_llm_text(ok)["summary"] == "ngắn"
    with pytest.raises(LlmOutputInvalid):
        validate_llm_text({**ok, "summary": "từ " * 121})
    with pytest.raises(LlmOutputInvalid):
        validate_llm_text({**ok, "reasons": "không phải mảng"})


def test_llm_settings_never_expose_key() -> None:
    settings = LlmSettings.from_env({"LLM_PROVIDER": "groq", "LLM_MODEL": "m", "LLM_API_KEY": "secret-key"})
    assert settings is not None and "secret-key" not in repr(settings)
    assert LlmSettings.from_env({}) is None
