"""Định dạng của bản phát hành LMD-2023 thật (nhãn số, hai cột thời gian) và dự phòng chia interleaved_blocks."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from pipeline.common.errors import PipelineError
from pipeline.data.lmd import normalize_label
from pipeline.data.split import INTERLEAVED_BLOCKS, split_by_time
from pipeline.data.sysmon import canonicalize_columns


@pytest.mark.parametrize(
    ("value", "expected"),
    [("0", "Normal"), ("1", "EoRS"), ("2", "EoHT"), ("1.0", "EoRS"), ("7", None), ("EoRS", "EoRS"), ("normal", "Normal")],
)
def test_normalize_label_accepts_numeric_codes(value: str, expected: str | None) -> None:
    assert normalize_label(value) == expected


def test_time_column_prefers_full_datetime() -> None:
    raw = pd.DataFrame(
        {"SystemTime": ["2022-10-10 10:35:33.000000"], "UtcTime": ["30:32.4"], "EventID": ["1"], "ID": ["9"]}
    )
    out = canonicalize_columns(raw)
    assert out["UtcTime"].tolist() == ["2022-10-10 10:35:33.000000"]
    assert out["UtcTime__alt"].tolist() == ["30:32.4"]
    assert out["EventID"].tolist() == ["1"]
    assert not out.columns.duplicated().any()


def _tail_attack_frame(n: int = 2000, n_pos: int = 160) -> pd.DataFrame:
    ts = pd.date_range("2023-01-01", periods=n, freq="min", tz="UTC")
    label = np.zeros(n, dtype=np.int64)
    label[-n_pos:] = 1  # như LMD-2023 thật: mọi tấn công dồn ở cuối
    return pd.DataFrame({"ts": ts, "event_uid": [f"u{i:05d}" for i in range(n)], "label": label})


def test_tail_attacks_infeasible_without_fallback() -> None:
    with pytest.raises(PipelineError):
        split_by_time(_tail_attack_frame())


def test_interleaved_blocks_gives_every_split_positives() -> None:
    result = split_by_time(_tail_attack_frame(), fallback=INTERLEAVED_BLOCKS, n_blocks=100)
    per_split = result.frame.groupby("split")["label"].sum()
    assert set(per_split.index) == {"train", "val", "test"}
    assert (per_split > 0).all()
    assert result.report["policy"] == INTERLEAVED_BLOCKS
    sizes = result.frame["split"].value_counts(normalize=True)
    assert sizes["train"] == pytest.approx(0.6, abs=0.05)


def test_chunked_lmd_read_matches_single_pass(tmp_path) -> None:
    # Đọc theo khúc (để Kaggle/Colab không hết RAM) phải cho đúng các dòng, row_id và event_uid như đọc một lần.
    from pipeline.data.anonymize import Anonymizer
    from pipeline.data.lmd import map_lmd_file, map_lmd_frame

    rows = 23
    raw = pd.DataFrame(
        {
            "SystemTime": [f"2022-10-10 10:{i:02d}:00.000000" for i in range(rows)],
            "EventID": ["1", "3"] * 11 + ["1"],
            "Computer": ["WIN10"] * rows,
            "Image": [f"C:\p{i}.exe" for i in range(rows)],
            "Unused": ["x"] * rows,
            "Label": ["0", "1", "2", "9"] * 5 + ["0", "0", "1"],
        }
    )
    path = tmp_path / "lmd.csv"
    raw.to_csv(path, index=False)
    anonymizer = Anonymizer("test-key")
    whole, unknown_whole = map_lmd_frame(pd.read_csv(path, dtype=str), path.name, anonymizer)
    chunked, unknown_chunked = map_lmd_file(path, anonymizer, chunk_rows=5)
    assert unknown_chunked == unknown_whole == 5
    pd.testing.assert_frame_equal(chunked.reset_index(drop=True), whole.reset_index(drop=True), check_dtype=False)
    assert chunked["event_uid"].is_unique
