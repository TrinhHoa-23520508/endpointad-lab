"""FR-DAT-007 / BR-05: track W chia theo thời gian 60/20/20 (dự phòng khối thời gian); track L giữ split gốc."""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import combinations

import numpy as np
import pandas as pd

from pipeline.common.errors import SPLIT_INFEASIBLE, PipelineError
from pipeline.schema import SPLITS

CHRONOLOGICAL = "chronological"
TIME_BLOCKS = "time_blocks"
INTERLEAVED_BLOCKS = "interleaved_blocks"
FALLBACK_NONE = "none"
HOST_ORIGINAL = "host_original"
MIN_POSITIVE_SHARE = 0.01
N_TIME_BLOCKS = 10
BLOCKS_PER_SPLIT = {"train": 6, "val": 2, "test": 2}
# Mẫu 6/2/2 lặp theo thứ tự thời gian, dùng riêng cho khối có dương và khối chỉ âm (dự phòng 3).
INTERLEAVE_PATTERN = ("train", "val", "train", "test", "train", "train", "val", "train", "test", "train")
DEFAULT_INTERLEAVED_BLOCKS = 100


@dataclass(frozen=True)
class SplitRatios:
    train: float = 0.6
    val: float = 0.2
    test: float = 0.2


@dataclass
class SplitResult:
    frame: pd.DataFrame
    report: dict[str, object] = field(default_factory=dict)


def split_by_time(
    df: pd.DataFrame,
    ratios: SplitRatios = SplitRatios(),
    fallback: str = FALLBACK_NONE,
    n_blocks: int = DEFAULT_INTERLEAVED_BLOCKS,
) -> SplitResult:
    """Chia theo thời gian; split nào < 1% tổng dương → khối thời gian 6/2/2; vẫn không được → SPLIT_INFEASIBLE.

    `fallback="interleaved_blocks"` (LỆCH SRS, chờ MAN-REV-006) thêm bước dự phòng thứ ba: cắt `n_blocks`
    khối liền nhau theo thời gian, gán khối có dương và khối chỉ âm theo mẫu 6/2/2 lặp lại. Cần cho LMD-2023
    thật, nơi mọi sự kiện tấn công nằm trong 2 ngày cuối nên hai cách trên đều không chia được.
    """
    ordered = df.sort_values(["ts", "event_uid"], kind="mergesort").reset_index(drop=True)
    total_pos = int(ordered["label"].sum())
    if total_pos == 0:
        raise PipelineError(
            SPLIT_INFEASIBLE, "track W không có sự kiện dương nào", "Kiểm tra nhãn nguồn (MAN-REV-006)."
        )
    chrono = _chronological(ordered, ratios)
    if _min_positive_share(chrono.frame, total_pos) >= MIN_POSITIVE_SHARE:
        return chrono
    blocks = _time_blocks(ordered)
    if _min_positive_share(blocks.frame, total_pos) >= MIN_POSITIVE_SHARE:
        return blocks
    if fallback == INTERLEAVED_BLOCKS:
        interleaved = _interleaved_blocks(ordered, n_blocks)
        if _min_positive_share(interleaved.frame, total_pos) >= MIN_POSITIVE_SHARE:
            return interleaved
    raise PipelineError(
        SPLIT_INFEASIBLE,
        f"không split nào đạt ≥ {MIN_POSITIVE_SHARE:.0%} tổng dương (chronological lẫn time_blocks)",
        "Chờ quyết định MAN-REV-006 (đổi nguồn/chính sách chia).",
    )


def _chronological(ordered: pd.DataFrame, ratios: SplitRatios) -> SplitResult:
    n = len(ordered)
    b1 = ordered["ts"].iloc[min(int(n * ratios.train), n - 1)]
    b2 = ordered["ts"].iloc[min(int(n * (ratios.train + ratios.val)), n - 1)]
    split = np.where(ordered["ts"] < b1, "train", np.where(ordered["ts"] < b2, "val", "test"))
    frame = ordered.assign(split=split)
    report = {
        "method": "time_60_20_20",
        "policy": CHRONOLOGICAL,
        "boundaries": {"train_end": _iso(b1), "val_end": _iso(b2)},
    }
    return SplitResult(frame, report)


def _time_blocks(ordered: pd.DataFrame) -> SplitResult:
    block_id = np.minimum((np.arange(len(ordered)) * N_TIME_BLOCKS) // len(ordered), N_TIME_BLOCKS - 1)
    pos_per_block = ordered.groupby(block_id)["label"].sum().reindex(range(N_TIME_BLOCKS), fill_value=0).to_numpy()
    assignment = _best_block_assignment(pos_per_block)
    split = np.array([assignment[b] for b in block_id])
    frame = ordered.assign(split=split)
    edges = [_iso(ordered["ts"].iloc[int(np.argmax(block_id == b))]) for b in range(N_TIME_BLOCKS)]
    report = {
        "method": "time_blocks_10_6_2_2",
        "policy": TIME_BLOCKS,
        "boundaries": {"block_starts": edges, "block_split": [assignment[b] for b in range(N_TIME_BLOCKS)]},
    }
    return SplitResult(frame, report)


def _interleaved_blocks(ordered: pd.DataFrame, n_blocks: int) -> SplitResult:
    n_blocks = max(len(INTERLEAVE_PATTERN), min(n_blocks, len(ordered)))
    block_id = np.minimum((np.arange(len(ordered)) * n_blocks) // len(ordered), n_blocks - 1)
    has_pos = ordered.groupby(block_id)["label"].sum().reindex(range(n_blocks), fill_value=0).to_numpy() > 0
    assignment: dict[int, str] = {}
    for group in (np.flatnonzero(has_pos), np.flatnonzero(~has_pos)):
        for i, block in enumerate(group):
            assignment[int(block)] = INTERLEAVE_PATTERN[i % len(INTERLEAVE_PATTERN)]
    split = np.array([assignment[int(b)] for b in block_id])
    frame = ordered.assign(split=split)
    starts = np.searchsorted(block_id, np.arange(n_blocks))
    report = {
        "method": f"interleaved_blocks_{n_blocks}_6_2_2",
        "policy": INTERLEAVED_BLOCKS,
        "deviation": (
            "Lệch FR-DAT-007: khối thời gian xen kẽ (chờ MAN-REV-006); khối có dương gán riêng theo mẫu 6/2/2."
        ),
        "boundaries": {
            "block_starts": [_iso(ordered["ts"].iloc[int(i)]) for i in starts],
            "block_split": [assignment[b] for b in range(n_blocks)],
            "positive_blocks": [int(b) for b in np.flatnonzero(has_pos)],
        },
    }
    return SplitResult(frame, report)


def _best_block_assignment(pos_per_block: np.ndarray) -> dict[int, str]:
    total = max(int(pos_per_block.sum()), 1)
    blocks = range(N_TIME_BLOCKS)
    best: tuple[float, tuple[int, ...]] | None = None
    best_assign: dict[int, str] = {}
    for test_blocks in combinations(blocks, BLOCKS_PER_SPLIT["test"]):
        rest = [b for b in blocks if b not in test_blocks]
        for val_blocks in combinations(rest, BLOCKS_PER_SPLIT["val"]):
            assign = {b: "train" for b in blocks} | {b: "val" for b in val_blocks} | {b: "test" for b in test_blocks}
            shares = [sum(pos_per_block[b] for b in blocks if assign[b] == s) / total for s in SPLITS]
            key = (min(shares), tuple(test_blocks) + tuple(val_blocks))
            if best is None or key > best:
                best, best_assign = key, assign
    return best_assign


def _min_positive_share(frame: pd.DataFrame, total_pos: int) -> float:
    per_split = frame.groupby("split")["label"].sum().reindex(list(SPLITS), fill_value=0)
    return float(per_split.min()) / total_pos


def _iso(ts: pd.Timestamp) -> str:
    return pd.Timestamp(ts).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def host_split_report(df: pd.DataFrame) -> dict[str, object]:
    hosts = {s: sorted(df.loc[df["split"] == s, "host_id"].unique().tolist()) for s in SPLITS}
    return {"method": "original_by_host", "policy": HOST_ORIGINAL, "hosts": hosts}


def hosts_overlap(df: pd.DataFrame) -> list[str]:
    per_host = df.groupby("host_id")["split"].nunique()
    return sorted(per_host[per_host > 1].index.tolist())
