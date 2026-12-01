"""FR-DAT-008: khóa sự kiện = SHA-1 các trường đặc trưng đã chuẩn hóa (không ts, không định danh); cờ `dup_in_train`."""

from __future__ import annotations

import hashlib

import pandas as pd

from pipeline.data.events import DUP_COLUMN
from pipeline.schema import BETH_FLAG_COLUMNS

DEDUP_KEY_FIELDS: tuple[str, ...] = (
    "os_family",
    "log_channel",
    "event_category",
    "event_code",
    "process_name",
    "parent_process_name",
    "command_line",
    "target",
    "outcome",
    "num_args",
    *BETH_FLAG_COLUMNS,
)
_SEPARATOR = "\x1f"


def event_dedup_keys(df: pd.DataFrame) -> pd.Series:
    fields = [f for f in DEDUP_KEY_FIELDS if f in df.columns]
    normalized = [df[f].astype(object).where(df[f].notna(), "").astype(str).str.strip().str.lower() for f in fields]
    joined = normalized[0].str.cat(normalized[1:], sep=_SEPARATOR) if fields else pd.Series("", index=df.index)
    return pd.Series([hashlib.sha1(k.encode()).hexdigest() for k in joined], index=df.index, dtype=object)


def flag_dup_in_train(df: pd.DataFrame, train_keys: set[str]) -> pd.DataFrame:
    """Chỉ dòng split=test được đánh dấu; train/val luôn False."""
    keys = event_dedup_keys(df)
    is_test = df["split"] == "test"
    return df.assign(**{DUP_COLUMN: is_test & keys.isin(train_keys)})


def train_keys_of(df: pd.DataFrame) -> set[str]:
    return set(event_dedup_keys(df[df["split"] == "train"]).tolist())


def dup_rate(df: pd.DataFrame) -> float | None:
    test = df[df["split"] == "test"]
    if test.empty:
        return None
    return float(test[DUP_COLUMN].mean())
