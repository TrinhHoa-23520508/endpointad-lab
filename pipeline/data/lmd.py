"""FR-DAT-002: nạp LMD-2023 (CSV Sysmon gán nhãn Normal/EoRS/EoHT) → `endpoint_event` track W.

Giả định (ghi trong DATA_GUIDE §3): mọi `*.csv` dưới data/raw/lmd2023/ là một phần của tập; cột nhãn tên
`Label`/`Class`/`label`…; giá trị chứa "eors"/"eoht"/"normal" (không phân biệt hoa thường).
"""

from __future__ import annotations

import logging
import re
from collections.abc import Iterator
from pathlib import Path

import pandas as pd

from pipeline.common.errors import DATA_SCHEMA_MISMATCH, DATA_SOURCE_MISSING, PipelineError
from pipeline.data.anonymize import Anonymizer
from pipeline.data.attack import LMD_LABEL_TECHNIQUE, tactic_of
from pipeline.data.events import event_uids
from pipeline.data.sysmon import blank_placeholders, is_sysmon_column, map_sysmon

log = logging.getLogger(__name__)

SOURCE = "lmd2023"
LABEL_ALIASES = ("label", "labels", "class", "category", "attacktype", "tag")
PUBLISHED_COUNTS: dict[str, int] = {"Normal": 1_611_637, "EoRS": 110_746, "EoHT": 30_507}
PUBLISHED_TOLERANCE = 0.01
CSV_CHUNK_ROWS = 250_000
# Bản CSV thật điền "0"/"-" vào trường không thuộc loại sự kiện (vd. CommandLine của Event 3). Không bỏ
# các giá trị này thì sự kiện cấy từ EVTX (trường thật sự rỗng) bị phân biệt chỉ nhờ mẫu rỗng
# → rò rỉ (adversarial AUC 1,0).
PLACEHOLDERS: frozenset[str] = frozenset({"0", "0.0", "-", ""})


# Bản phát hành thật (Google Drive của tác giả, tệp "[Labelled]checked.csv") mã hóa nhãn bằng số:
# 0 = Normal, 1 = EoRS, 2 = EoHT (đối chiếu số lượng công bố: 1.611.619 / 110.710 / 30.507).
NUMERIC_LABELS: dict[str, str] = {"0": "Normal", "1": "EoRS", "2": "EoHT"}


def normalize_label(value: object) -> str | None:
    raw = str(value).strip()
    numeric = re.fullmatch(r"(\d+)(?:\.0+)?", raw)
    if numeric:
        return NUMERIC_LABELS.get(numeric.group(1))
    text = re.sub(r"[^a-z]", "", raw.lower())
    if "eors" in text:
        return "EoRS"
    if "eoht" in text:
        return "EoHT"
    if text in ("normal", "benign", "") or text.startswith("normal"):
        return "Normal"
    return None


def find_label_column(columns: list[str]) -> str:
    for col in columns:
        if re.sub(r"[^a-z]", "", str(col).lower()) in LABEL_ALIASES:
            return col
    raise PipelineError(
        DATA_SCHEMA_MISMATCH,
        f"không tìm thấy cột nhãn LMD trong {columns[:20]}…",
        "Đổi tên cột nhãn thành `Label` hoặc thêm bí danh vào LABEL_ALIASES.",
    )


def label_lmd(mapped: pd.DataFrame, labels: pd.Series) -> pd.DataFrame:
    """Normal → 0, EoRS/EoHT → 1; technique theo nhãn gốc (FR-XAI-002, nguồn lmd_label)."""
    labels = pd.Series(labels.to_numpy(), index=mapped.index)
    technique = labels.map(LMD_LABEL_TECHNIQUE)
    return mapped.assign(
        label=(labels != "Normal").astype("int8"),
        label_class=labels,
        label_source="original",
        attack_technique=technique.astype(object).where(technique.notna(), None),
        attack_tactic=technique.map(tactic_of),
        scenario="T1",
        track="W",
    )


def map_lmd_frame(raw: pd.DataFrame, source_file: str, anonymizer: Anonymizer) -> tuple[pd.DataFrame, int]:
    labels = raw[find_label_column(list(raw.columns))].map(normalize_label)
    unknown = int(labels.isna().sum())
    known = labels.notna().to_numpy()
    mapped = map_sysmon(blank_placeholders(raw, PLACEHOLDERS), SOURCE, source_file, anonymizer)[known]
    return label_lmd(mapped, labels[known]), unknown


def read_lmd_chunks(path: Path, chunk_rows: int = CSV_CHUNK_ROWS) -> Iterator[pd.DataFrame]:
    """Đọc theo khúc, chỉ cột nhãn và các cột Sysmon được ánh xạ (20/94 cột của LMD-2023): đỉnh RAM thấp."""
    header = list(pd.read_csv(path, nrows=0).columns)
    label = find_label_column(header)
    wanted = [c for c in header if c == label or is_sysmon_column(c)]
    yield from pd.read_csv(path, dtype=str, usecols=wanted, chunksize=chunk_rows)


def map_lmd_file(path: Path, anonymizer: Anonymizer, chunk_rows: int = CSV_CHUNK_ROWS) -> tuple[pd.DataFrame, int]:
    """Ánh xạ từng khúc; row_id/event_uid tính theo vị trí dòng trong cả tệp nên giống hệt khi đọc một lần."""
    frames, unknown, offset = [], 0, 0
    for chunk in read_lmd_chunks(path, chunk_rows):
        mapped, chunk_unknown = map_lmd_frame(chunk.reset_index(drop=True), path.name, anonymizer)
        if offset:
            mapped["row_id"] = mapped["row_id"] + offset
            mapped["event_uid"] = event_uids(mapped["source_dataset"], mapped["source_file"], mapped["row_id"])
        offset += len(chunk)
        unknown += chunk_unknown
        frames.append(mapped)
    return pd.concat(frames, ignore_index=True), unknown


def load_lmd(raw_dir: Path, patterns: list[str], anonymizer: Anonymizer) -> tuple[pd.DataFrame, dict[str, int]]:
    files = sorted({p for pattern in patterns for p in raw_dir.glob(pattern) if p.is_file()})
    if not files:
        raise PipelineError(
            DATA_SOURCE_MISSING,
            f"không thấy CSV LMD-2023 trong {raw_dir} ({patterns})",
            "Tải và giải nén LMD-2023 theo local-docs/DATA_GUIDE.md §3.",
        )
    frames, rejected = [], {"unknown_label": 0}
    for path in files:
        log.info("Đọc LMD-2023 %s", path.name)
        mapped, unknown = map_lmd_file(path, anonymizer)
        frames.append(mapped)
        rejected["unknown_label"] += unknown
    return pd.concat(frames, ignore_index=True), rejected


def published_count_notes(df: pd.DataFrame) -> list[str]:
    counts = df["label_class"].value_counts()
    notes = []
    for cls, expected in PUBLISHED_COUNTS.items():
        got = int(counts.get(cls, 0))
        deviation = abs(got - expected) / expected
        status = "khớp" if deviation <= PUBLISHED_TOLERANCE else "LỆCH – cần giải thích"
        notes.append(f"{cls}: {got} so với công bố {expected} (lệch {deviation:.2%}, {status})")
    return notes
