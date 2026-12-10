"""Quick-test sampling keeps every split and its positives."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import sample_processed as S  # noqa: E402


def _frame(n: int = 100) -> pd.DataFrame:
    split = ["train"] * 60 + ["val"] * 20 + ["test"] * 20
    label = [1 if i % 10 == 0 else 0 for i in range(n)]
    return pd.DataFrame({"event_uid": [f"u{i}" for i in range(n)], "split": split[:n], "label": label})


def test_every_split_kept(tmp_path: Path) -> None:
    out = S.sample_frame(_frame(), 5)
    assert set(out["split"]) == {"train", "val", "test"}
    assert len(out) == 20
    assert out.groupby("split")["label"].sum().gt(0).all()


def test_copies_bench_and_marks_stats(tmp_path: Path) -> None:
    src, dst = tmp_path / "src", tmp_path / "dst"
    (src / "bench").mkdir(parents=True)
    _frame().to_parquet(src / "track_W.parquet", index=False)
    (src / "bench" / "bench_stats.json").write_text(json.dumps({"synthetic": False}), encoding="utf-8")
    sizes = S.sample_processed(src, dst, 4)
    assert sizes == {"track_W.parquet": 25}
    assert json.loads((dst / "bench" / "bench_stats.json").read_text())["sampled_every"] == 4
