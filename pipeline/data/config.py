"""Nạp và kiểm `configs/bench.yaml` theo `configs/schema/bench.schema.json` (sai → CONFIG_INVALID)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import jsonschema
import yaml

from pipeline.common.errors import CONFIG_INVALID, PipelineError
from pipeline.data.inject import InjectConfig
from pipeline.data.split import DEFAULT_INTERLEAVED_BLOCKS, FALLBACK_NONE, SplitRatios

SCHEMA_PATH = Path(__file__).resolve().parents[2] / "configs" / "schema" / "bench.schema.json"
RATIO_SUM_TOLERANCE = 1e-6


@dataclass(frozen=True)
class BenchConfig:
    seed: int
    raw_dir: Path
    out_dir: Path
    checksums: Path | None
    track_w_source: str
    track_w_files: tuple[str, ...]
    ratios: SplitRatios
    beth_anchor_utc: str
    technique_map: Path
    inject: InjectConfig
    split_fallback: str = FALLBACK_NONE
    split_blocks: int = DEFAULT_INTERLEAVED_BLOCKS
    attack_rules: Path | None = None
    extra: dict[str, object] = field(default_factory=dict)


def load_config(path: Path, base_dir: Path | None = None) -> BenchConfig:
    doc = _read_yaml(Path(path))
    _validate(doc)
    base = base_dir or Path.cwd()
    split = doc["track_w"].get("split", {"train": 0.6, "val": 0.2, "test": 0.2})
    if abs(sum(split.values()) - 1.0) > RATIO_SUM_TOLERANCE:
        raise PipelineError(CONFIG_INVALID, f"track_w.split phải cộng bằng 1 (đang {sum(split.values())})")
    inject = doc["inject"]
    return BenchConfig(
        seed=doc["seed"],
        raw_dir=base / doc["raw_dir"],
        out_dir=base / doc["out_dir"],
        checksums=base / doc["checksums"] if doc.get("checksums") else None,
        track_w_source=doc["track_w"]["source"],
        track_w_files=tuple(doc["track_w"].get("files", ["**/*.csv"])),
        ratios=SplitRatios(**split),
        split_fallback=doc["track_w"].get("split_fallback", FALLBACK_NONE),
        split_blocks=doc["track_w"].get("split_blocks", DEFAULT_INTERLEAVED_BLOCKS),
        beth_anchor_utc=doc["track_l"].get("anchor_utc", "2021-01-01T00:00:00Z"),
        technique_map=base / inject["technique_map"],
        inject=InjectConfig(
            repeats=inject.get("repeats", 3),
            seed=doc["seed"],
            seen_techniques=frozenset(inject.get("seen_techniques", ["T1210", "T1550.002", "T1550.003"])),
            hosts=tuple(inject.get("hosts", [])),
        ),
        attack_rules=base / doc["attack_rules"] if doc.get("attack_rules") else None,
    )


def _read_yaml(path: Path) -> dict[str, object]:
    if not path.is_file():
        raise PipelineError(CONFIG_INVALID, f"không thấy tệp cấu hình {path}")
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as err:
        raise PipelineError(CONFIG_INVALID, f"YAML không hợp lệ: {err}") from err
    if not isinstance(doc, dict):
        raise PipelineError(CONFIG_INVALID, f"{path} phải là một ánh xạ YAML")
    return doc


def _validate(doc: dict[str, object]) -> None:
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    errors = sorted(jsonschema.Draft202012Validator(schema).iter_errors(doc), key=lambda e: list(e.path))
    if errors:
        details = "; ".join(f"{'.'.join(map(str, e.path)) or '<gốc>'}: {e.message}" for e in errors[:5])
        raise PipelineError(
            CONFIG_INVALID, f"bench.yaml sai schema – {details}", "Sửa theo configs/schema/bench.schema.json."
        )
