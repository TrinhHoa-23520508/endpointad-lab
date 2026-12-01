"""Đọc dữ liệu đã xử lý (PROCESSED_DATA_CONTRACT) và dựng khung theo kịch bản."""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from pipeline.common.errors import DATA_SCHEMA_MISMATCH, DATA_SOURCE_MISSING, PipelineError
from pipeline.schema import REQUIRED_COLUMNS

log = logging.getLogger(__name__)

TRACK_FILES = {"W": "track_W.parquet", "L": "track_L.parquet"}
INJECTED_FILE = "injected_T3.parquet"
TRACK_SCENARIOS: dict[str, tuple[str, ...]] = {"W": ("T1", "T3"), "L": ("T2",)}
PRIMARY_SCENARIO = {"W": "T1", "L": "T2"}
DUP_COLUMN = "dup_in_train"
DEDUP_FIELDS = (
    "event_category",
    "event_code",
    "process_name",
    "parent_process_name",
    "command_line",
    "target",
    "outcome",
    "num_args",
)


@dataclass(frozen=True)
class TrackData:
    track: str
    train: pd.DataFrame
    val: pd.DataFrame
    scenarios: dict[str, pd.DataFrame]


def load_tracks(data_dir: Path) -> dict[str, TrackData]:
    data_dir = Path(data_dir)
    tracks: dict[str, TrackData] = {}
    for track, name in TRACK_FILES.items():
        path = data_dir / name
        if not path.is_file():
            log.warning("thiếu %s – bỏ qua track %s", path, track)
            continue
        tracks[track] = _track_data(track, _read(path), data_dir)
    if not tracks:
        raise PipelineError(
            DATA_SOURCE_MISSING,
            f"không có track_W.parquet / track_L.parquet trong {data_dir}",
            "Chạy `python -m pipeline.data synth --out data/processed --seed 42` hoặc `pipeline.data build`",
        )
    return tracks


def _read(path: Path) -> pd.DataFrame:
    df = pd.read_parquet(path)
    missing = [c for c in (*REQUIRED_COLUMNS, "event_uid", "label", "split") if c not in df.columns]
    if missing:
        raise PipelineError(DATA_SCHEMA_MISMATCH, f"{path} thiếu cột {missing}", "Xem PROCESSED_DATA_CONTRACT.md")
    df["ts"] = pd.to_datetime(df["ts"], utc=True)
    df["label"] = df["label"].fillna(0).astype("int64")
    return df


def sort_stream(df: pd.DataFrame) -> pd.DataFrame:
    return df.sort_values(["ts", "event_uid"], kind="mergesort").reset_index(drop=True)


def _track_data(track: str, df: pd.DataFrame, data_dir: Path) -> TrackData:
    parts = {s: sort_stream(df[df["split"] == s]) for s in ("train", "val", "test")}
    for split, part in parts.items():
        if part.empty:
            raise PipelineError(DATA_SCHEMA_MISMATCH, f"track {track} không có split {split}")
    train_keys = set(dedup_keys(parts["train"]))
    test = _with_dup_flag(parts["test"], train_keys)
    scenarios = {PRIMARY_SCENARIO[track]: test.assign(scenario=PRIMARY_SCENARIO[track])}
    if track == "W":
        scenarios["T3"] = _t3_frame(test, data_dir, train_keys)
    return TrackData(track, parts["train"], parts["val"], scenarios)


def _t3_frame(test: pd.DataFrame, data_dir: Path, train_keys: set[str]) -> pd.DataFrame:
    path = data_dir / INJECTED_FILE
    if not path.is_file():
        log.warning("thiếu %s – T3 chỉ gồm test T1", path)
        return test.assign(scenario="T3")
    injected = _with_dup_flag(_read(path).assign(split="test"), train_keys)
    return sort_stream(pd.concat([test, injected], ignore_index=True).assign(scenario="T3", track="W"))


def _with_dup_flag(df: pd.DataFrame, train_keys: set[str]) -> pd.DataFrame:
    if DUP_COLUMN in df.columns and df[DUP_COLUMN].notna().all():
        return df.assign(**{DUP_COLUMN: df[DUP_COLUMN].astype(bool)})
    return df.assign(**{DUP_COLUMN: [k in train_keys for k in dedup_keys(df)]})


def dedup_keys(df: pd.DataFrame) -> list[str]:
    """FR-DAT-008: SHA-1 các trường đặc trưng đã chuẩn hóa (bỏ ts và định danh)."""
    cols = [_as_text(df[c]) if c in df.columns else pd.Series([""] * len(df), index=df.index) for c in DEDUP_FIELDS]
    joined = cols[0].str.cat(cols[1:], sep="\x1f")
    return [hashlib.sha1(s.encode("utf-8")).hexdigest() for s in joined]


def _as_text(values: pd.Series) -> pd.Series:
    return values.astype(object).where(values.notna(), "").astype(str)
