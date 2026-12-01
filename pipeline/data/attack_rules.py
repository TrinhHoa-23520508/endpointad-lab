"""Luật ATT&CK nháp (`configs/attack_rules.yaml`, độ tin cậy LOW, FR-XAI-002 bậc 3) – nạp, kiểm và so khớp.

Định dạng: `rules: [{id, technique_id, approved, reviewed_by, match: {<field>: [values] |
<field>_contains: [substr] | <field>_regex: "re"}}]`. Điều kiện AND, giá trị trong danh sách OR, không phân biệt
hoa thường. Trường không tồn tại trong khung → luật không khớp.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import yaml

from pipeline.common.errors import CONFIG_INVALID, PipelineError
from pipeline.data.attack import TECHNIQUES

RULE_CONFIDENCE = "LOW"
MATCH_COLUMNS = ["event_uid", "technique_id", "confidence", "rule_id"]
_SUFFIXES = ("_contains", "_regex")


@dataclass(frozen=True)
class Condition:
    field: str
    op: str  # in | contains | regex
    values: tuple[str, ...]


@dataclass(frozen=True)
class AttackRule:
    rule_id: str
    technique_id: str
    approved: bool
    conditions: tuple[Condition, ...]


def load_rules(path: Path) -> list[AttackRule]:
    try:
        doc = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as err:
        raise PipelineError(CONFIG_INVALID, f"không đọc được {path}: {err}") from err
    rules = [_parse(r) for r in doc.get("rules", [])]
    unknown = sorted({r.technique_id for r in rules} - set(TECHNIQUES))
    if unknown:
        raise PipelineError(CONFIG_INVALID, f"luật dùng technique không có trong catalog: {unknown}")
    return rules


def _parse(raw: dict[str, object]) -> AttackRule:
    match = raw.get("match")
    if not isinstance(match, dict) or not match:
        raise PipelineError(CONFIG_INVALID, f"luật {raw.get('id')}: thiếu match")
    conditions = tuple(_condition(key, value) for key, value in match.items())
    return AttackRule(str(raw["id"]), str(raw["technique_id"]), bool(raw.get("approved", False)), conditions)


def _condition(key: str, value: object) -> Condition:
    for suffix in _SUFFIXES:
        if key.endswith(suffix):
            values = (value,) if isinstance(value, str) else tuple(value)
            return Condition(key[: -len(suffix)], suffix[1:], tuple(str(v) for v in values))
    if not isinstance(value, list):
        raise PipelineError(CONFIG_INVALID, f"điều kiện {key} phải là danh sách giá trị")
    return Condition(key, "in", tuple(str(v) for v in value))


def rule_mask(df: pd.DataFrame, rule: AttackRule) -> pd.Series:
    mask = pd.Series(True, index=df.index)
    for cond in rule.conditions:
        if cond.field not in df.columns:
            return pd.Series(False, index=df.index)
        values = df[cond.field].astype(object).where(df[cond.field].notna(), "").astype(str).str.lower()
        mask &= _apply(values, cond)
    return mask


def _apply(values: pd.Series, cond: Condition) -> pd.Series:
    if cond.op == "in":
        return values.isin([v.lower() for v in cond.values])
    if cond.op == "contains":
        needles = [v.lower() for v in cond.values]
        return values.map(lambda v: any(n in v for n in needles)).astype(bool)
    patterns = [re.compile(v, re.IGNORECASE) for v in cond.values]
    return values.map(lambda v: any(p.search(v) for p in patterns)).astype(bool)


def match_rules(df: pd.DataFrame, rules: list[AttackRule]) -> pd.DataFrame:
    """→ `event_uid, technique_id, confidence, rule_id` (một dòng mỗi cặp sự kiện–luật khớp)."""
    hits = [
        pd.DataFrame(
            {
                "event_uid": df.loc[rule_mask(df, r), "event_uid"],
                "technique_id": r.technique_id,
                "confidence": RULE_CONFIDENCE,
                "rule_id": r.rule_id,
            }
        )
        for r in rules
    ]
    return pd.concat(hits, ignore_index=True) if hits else pd.DataFrame(columns=MATCH_COLUMNS)
