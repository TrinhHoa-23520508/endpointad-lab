"""FR-DAT-009 / BR-06: cấy chuỗi tấn công mẫu vào khoảng thời gian test của track W trên host/user test."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from pipeline.common.errors import INJECTION_TECHNIQUE_SEEN, PipelineError
from pipeline.data.attack import tactic_of
from pipeline.data.events import event_uids


@dataclass(frozen=True)
class InjectConfig:
    repeats: int = 3
    seed: int = 42
    seen_techniques: frozenset[str] = frozenset({"T1210", "T1550.002", "T1550.003"})
    hosts: tuple[str, ...] = ()


@dataclass
class InjectResult:
    events: pd.DataFrame
    excluded: dict[str, str] = field(default_factory=dict)
    techniques: list[str] = field(default_factory=list)


def seen_in_train_val(track_w: pd.DataFrame) -> set[str]:
    trainval = track_w[track_w["split"].isin(["train", "val"]) & track_w["attack_technique"].notna()]
    return set(trainval["attack_technique"].astype(str))


def inject(samples: pd.DataFrame, track_w: pd.DataFrame, config: InjectConfig) -> InjectResult:
    """`samples`: sự kiện mẫu có `sample_id`, `attack_technique`, `ts`, `source_file`, `row_id`."""
    seen = seen_in_train_val(track_w) | set(config.seen_techniques)
    techniques = sorted(samples["attack_technique"].dropna().astype(str).unique())
    excluded = {t: INJECTION_TECHNIQUE_SEEN for t in techniques if t in seen}
    kept = [t for t in techniques if t not in excluded]
    if not kept:
        raise PipelineError(
            INJECTION_TECHNIQUE_SEEN,
            f"mọi technique cấy đều đã có trong train/val: {sorted(excluded)}",
            "Chọn technique khác trong configs/evtx_technique_map.csv (TBD-03).",
        )
    test = track_w[track_w["split"] == "test"]
    rng = np.random.default_rng(config.seed)
    usable = samples[samples["attack_technique"].isin(kept)]
    pieces = [
        _place(group, test, rng, rep, config.hosts)
        for _, group in usable.groupby("sample_id", sort=True)
        for rep in range(1, config.repeats + 1)
    ]
    events = pd.concat(pieces, ignore_index=True)
    return InjectResult(events=events, excluded=excluded, techniques=kept)


def _place(
    sample: pd.DataFrame, test: pd.DataFrame, rng: np.random.Generator, rep: int, host_pool: tuple[str, ...]
) -> pd.DataFrame:
    hosts = sorted(set(host_pool) & set(test["host_id"])) or sorted(test["host_id"].unique())
    host = hosts[int(rng.integers(len(hosts)))]
    host_events = test[test["host_id"] == host]
    sample = sample.sort_values("ts", kind="mergesort")
    duration = sample["ts"].max() - sample["ts"].min()
    start = _start_time(host_events, test["ts"].max() - duration, rng)
    out = sample.copy()
    out["ts"] = start + (sample["ts"] - sample["ts"].min())
    out["host_id"] = host
    out["user"] = np.where(out["user"].notna(), _main_user(host_events), None)
    out["source_file"] = out["source_file"].astype(str) + f"#rep{rep}"
    return _mark_injected(out)


def _start_time(host_events: pd.DataFrame, latest_start: pd.Timestamp, rng: np.random.Generator) -> pd.Timestamp:
    """Chọn mốc theo phân bố thời gian sự kiện thật của host (giữ nhịp ngày, giảm rò rỉ giờ-trong-ngày)."""
    candidates = host_events.loc[host_events["ts"] <= latest_start, "ts"].sort_values()
    if candidates.empty:
        return host_events["ts"].min()
    return candidates.iloc[int(rng.integers(len(candidates)))] + pd.Timedelta(milliseconds=int(rng.integers(1, 1000)))


def _main_user(host_events: pd.DataFrame) -> str | None:
    users = host_events["user"].dropna()
    if users.empty:
        return None
    return str(users.value_counts().sort_index().sort_values(ascending=False, kind="mergesort").index[0])


def _mark_injected(out: pd.DataFrame) -> pd.DataFrame:
    out = out.assign(
        label=1,
        label_source="injected",
        label_class=out["attack_technique"],
        attack_tactic=out["attack_technique"].map(tactic_of),
        split="test",
        scenario="T3",
        track="W",
    )
    out["event_uid"] = event_uids(out["source_dataset"], out["source_file"], out["row_id"])
    return out
