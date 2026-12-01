"""FR-XAI-002: ≤ 3 technique ứng viên theo ưu tiên cấy (HIGH) > nhãn gốc LMD (MEDIUM) > luật (LOW).

Định dạng luật (`configs/attack_rules.yaml`, bản sao JSON trong artifact `models/attack_rules.json`):
`rules: [{id, technique_id, approved?, match: {<field>: {equals|in|contains|regex: ..}}}]`; cũng nhận dạng rút gọn
`<field>: [..] | <field>_contains: [..] | <field>_regex: ".."`. Tệp `status: draft` → mọi luật là nháp.
Mọi điều kiện AND; trong một danh sách là OR; so khớp không phân biệt hoa thường.
`approved: false` → bỏ qua, trừ khi bật `xai.include_draft_rules` (chỉ hồ sơ demo).
"""

from __future__ import annotations

import json
import logging
import math
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

MAX_CANDIDATES = 3
LMD_LABEL_TECHNIQUES: dict[str, tuple[str, ...]] = {"EoRS": ("T1210",), "EoHT": ("T1550.002", "T1550.003")}
INJECTED_SOURCES = frozenset({"injected", "injected_live"})


@dataclass(frozen=True)
class Condition:
    field: str
    kind: str
    values: tuple[str, ...]
    pattern: re.Pattern[str] | None = None

    def matches(self, event: Mapping[str, Any]) -> bool:
        text = _text(event.get(self.field)).lower()
        if self.kind == "regex":
            return bool(self.pattern.search(text))
        if self.kind == "contains":
            return any(v in text for v in self.values)
        return text in self.values


@dataclass(frozen=True)
class Rule:
    rule_id: str
    technique_id: str
    conditions: tuple[Condition, ...]

    def matches(self, event: Mapping[str, Any]) -> bool:
        return bool(self.conditions) and all(c.matches(event) for c in self.conditions)


def _text(value: object) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    return str(value)


def parse_rules(raw: Any, include_draft: bool = False) -> list[Rule]:
    items = raw.get("rules", []) if isinstance(raw, Mapping) else (raw or [])
    file_draft = isinstance(raw, Mapping) and str(raw.get("status", "")).lower() == "draft"
    rules = []
    for i, item in enumerate(items):
        if not isinstance(item, Mapping):
            continue
        draft = item.get("approved") is False or (file_draft and item.get("approved") is not True)
        if draft and not include_draft:
            continue
        technique = item.get("technique_id") or item.get("technique")
        match = item.get("match") or {}
        if not technique or not isinstance(match, Mapping):
            log.warning("bỏ luật %s: thiếu technique_id/match", item.get("id", i))
            continue
        rules.append(Rule(str(item.get("id", f"rule_{i}")), str(technique), tuple(_conditions(match))))
    return rules


def _conditions(match: Mapping[str, Any]) -> Iterable[Condition]:
    for key, value in match.items():
        if isinstance(value, Mapping):
            yield from _operator_conditions(key, value)
            continue
        if key.endswith("_regex"):
            yield Condition(key.removesuffix("_regex"), "regex", (), re.compile(str(value), re.IGNORECASE))
            continue
        values = tuple(str(v).lower() for v in (value if isinstance(value, list | tuple) else [value]))
        if key.endswith("_contains"):
            yield Condition(key.removesuffix("_contains"), "contains", values)
        else:
            yield Condition(key, "equals", values)


def _operator_conditions(field: str, ops: Mapping[str, Any]) -> Iterable[Condition]:
    """Dạng `field: {equals|in|contains|regex: ...}` (configs/attack_rules.yaml của pipeline-data)."""
    for op, value in ops.items():
        values = tuple(str(v).lower() for v in (value if isinstance(value, list | tuple) else [value]))
        if op == "regex":
            yield Condition(field, "regex", (), re.compile(str(value), re.IGNORECASE))
        elif op == "contains":
            yield Condition(field, "contains", values)
        elif op in ("equals", "in"):
            yield Condition(field, "equals", values)
        else:
            raise ValueError(f"toán tử luật không hỗ trợ: {op}")


def load_rules_file(path: Path, include_draft: bool = False) -> list[Rule]:
    if not path.is_file():
        log.warning("không thấy luật ATT&CK %s – chỉ dùng nhãn cấy/LMD", path)
        return []
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".json":
        return parse_rules(json.loads(text), include_draft)
    import yaml

    return parse_rules(yaml.safe_load(text), include_draft)


class AttackMapper:
    def __init__(self, rules: list[Rule], catalog: list[Mapping[str, Any]]) -> None:
        self.rules = rules
        self.catalog = {str(c["technique_id"]): dict(c) for c in catalog}
        self._warned: set[str] = set()

    def candidates(self, event: Mapping[str, Any]) -> list[dict[str, Any]]:
        ranked: list[tuple[str, str, str]] = []
        technique = _text(event.get("attack_technique"))
        if technique and _text(event.get("label_source")) in INJECTED_SOURCES:
            ranked.append((technique, "HIGH", "injected"))
        for t in LMD_LABEL_TECHNIQUES.get(_text(event.get("label_class")), ()):
            ranked.append((t, "MEDIUM", "lmd_label"))
        for rule in self.rules:
            if rule.matches(event):
                ranked.append((rule.technique_id, "LOW", "rule"))
        return self._finalize(ranked)

    def _finalize(self, ranked: list[tuple[str, str, str]]) -> list[dict[str, Any]]:
        out, seen = [], set()
        for technique, confidence, source in ranked:
            if technique in seen:
                continue
            entry = self.catalog.get(technique)
            if entry is None:
                self._warn_missing(technique)
                continue
            seen.add(technique)
            out.append(
                {
                    "technique_id": technique,
                    "name": entry.get("name", technique),
                    "tactic": entry.get("tactic", ""),
                    "confidence": confidence,
                    "source": source,
                }
            )
            if len(out) == MAX_CANDIDATES:
                break
        return out

    def _warn_missing(self, technique: str) -> None:
        if technique not in self._warned:
            self._warned.add(technique)
            log.warning("technique %s không có trong attack_catalog – loại (FR-XAI-002)", technique)
