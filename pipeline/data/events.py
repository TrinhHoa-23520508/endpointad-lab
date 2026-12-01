"""Khung `endpoint_event` (DR-01): kiểu cột Parquet, event_uid, chuẩn hóa khung trước khi ghi (FR-DAT-004)."""

from __future__ import annotations

import hashlib
from collections.abc import Iterable
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from pipeline.common.errors import DATA_SCHEMA_MISMATCH, PipelineError
from pipeline.schema import BETH_FLAG_COLUMNS, EVENT_COLUMNS, REQUIRED_COLUMNS, TRACE_COLUMNS

RAW_MESSAGE_MAX_CHARS = 2000
DUP_COLUMN = "dup_in_train"
TS_TYPE = pa.timestamp("ms", tz="UTC")

_ARROW_TYPES: dict[str, pa.DataType] = {
    "ts": TS_TYPE,
    "num_args": pa.int32(),
    "label": pa.int8(),
    "row_id": pa.int64(),
    DUP_COLUMN: pa.bool_(),
    **{flag: pa.bool_() for flag in BETH_FLAG_COLUMNS},
}
_NOT_NULL_STRINGS = ("event_uid", "host_id", "os_family", "log_channel", "event_code", "label_source")


def event_uid(source_dataset: str, source_file: str, row_id: int | str) -> str:
    return hashlib.sha256(f"{source_dataset}|{source_file}|{row_id}".encode()).hexdigest()


def event_uids(source_dataset: pd.Series, source_file: pd.Series, row_id: pd.Series) -> pd.Series:
    keys = source_dataset.astype(str) + "|" + source_file.astype(str) + "|" + row_id.astype(str)
    return pd.Series([hashlib.sha256(k.encode()).hexdigest() for k in keys], index=keys.index, dtype=object)


def output_columns(frame_columns: Iterable[str]) -> list[str]:
    present = set(frame_columns)
    extras = [c for c in (*BETH_FLAG_COLUMNS, *TRACE_COLUMNS, DUP_COLUMN) if c in present]
    return [*EVENT_COLUMNS, *extras]


def arrow_schema(columns: list[str]) -> pa.Schema:
    return pa.schema([pa.field(c, _ARROW_TYPES.get(c, pa.string())) for c in columns])


def finalize_events(df: pd.DataFrame) -> pd.DataFrame:
    """Đủ cột theo DR-01 với kiểu chuẩn; thiếu cột tùy chọn → null; thiếu cột bắt buộc → lỗi."""
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise PipelineError(DATA_SCHEMA_MISMATCH, f"thiếu cột bắt buộc sau ánh xạ: {missing}")
    out = df.copy()
    for col in EVENT_COLUMNS:
        if col not in out.columns:
            out[col] = None
    out["ts"] = pd.to_datetime(out["ts"], utc=True).astype("datetime64[ms, UTC]")
    out["label"] = out["label"].fillna(0).astype("int8")
    out["num_args"] = pd.array(out["num_args"], dtype="Int32")
    out["raw_message"] = out["raw_message"].map(_truncate)
    return out[output_columns(out.columns)].reset_index(drop=True)


def _truncate(value: object) -> object:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return None
    text = str(value)
    return text[:RAW_MESSAGE_MAX_CHARS]


def sort_events(df: pd.DataFrame) -> pd.DataFrame:
    return df.sort_values(["ts", "host_id", "event_uid"], kind="mergesort").reset_index(drop=True)


def write_events(df: pd.DataFrame, path: Path) -> None:
    columns = output_columns(df.columns)
    table = pa.Table.from_pandas(_to_arrow_ready(df[columns]), schema=arrow_schema(columns), preserve_index=False)
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(table, path, compression="zstd")


def _to_arrow_ready(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for col in out.columns:
        if _ARROW_TYPES.get(col) is None:
            out[col] = out[col].astype(object).where(out[col].notna(), None)
            out[col] = out[col].map(lambda v: v if v is None else str(v))
    for col in _NOT_NULL_STRINGS:
        if out[col].isna().any():
            raise PipelineError(DATA_SCHEMA_MISMATCH, f"cột {col} có giá trị rỗng")
    return out


def read_events(path: Path) -> pd.DataFrame:
    return pq.read_table(path).to_pandas()


def drop_incomplete(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    """FR-DAT-004: loại bản ghi thiếu trường bắt buộc, đếm theo lý do."""
    rejected: dict[str, int] = {}
    mask = pd.Series(True, index=df.index)
    for col in REQUIRED_COLUMNS:
        bad = df[col].isna() | (df[col].astype(str).str.strip() == "")
        if bad.any():
            rejected[f"missing_{col}"] = int((bad & mask).sum())
        mask &= ~bad
    return df[mask].copy(), rejected
