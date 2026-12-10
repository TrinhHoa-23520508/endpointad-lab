"""Make a smaller copy of a processed benchmark for a quick end-to-end test run (NOT for reported results).

    python tools/sample_processed.py --src data/processed --dst data/processed-quick --every 5

Keeps every k-th row of each split of track_W and track_L (time order and the split assignment are preserved),
copies injected_T3 and bench/* unchanged, and marks bench_stats.json with `"sampled_every": k`.
The notebook's `quick` profile uses it so a run fits a laptop/free Colab; the resulting artifact records the sampling
in manifest.deviations through the experiment config's `notes`.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

import pandas as pd

TRACK_FILES = ("track_W.parquet", "track_L.parquet")


def sample_frame(frame: pd.DataFrame, every: int) -> pd.DataFrame:
    """Every k-th row within each split, so all splits (and their positives) stay represented."""
    parts = [part.iloc[::every] for _, part in frame.groupby("split", sort=False)]
    return pd.concat(parts).sort_index().reset_index(drop=True)


def sample_processed(src: Path, dst: Path, every: int) -> dict[str, int]:
    if every < 1:
        raise ValueError("--every must be ≥ 1")
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns(*TRACK_FILES))
    sizes: dict[str, int] = {}
    for name in TRACK_FILES:
        path = src / name
        if not path.is_file():
            continue
        sampled = sample_frame(pd.read_parquet(path), every)
        sampled.to_parquet(dst / name, index=False)
        sizes[name] = len(sampled)
    stats_path = dst / "bench" / "bench_stats.json"
    if stats_path.is_file():
        stats = json.loads(stats_path.read_text(encoding="utf-8"))
        stats["sampled_every"] = every
        stats_path.write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")
    return sizes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--src", type=Path, default=Path("data/processed"))
    parser.add_argument("--dst", type=Path, default=Path("data/processed-quick"))
    parser.add_argument("--every", type=int, default=5)
    args = parser.parse_args(argv)
    sizes = sample_processed(args.src, args.dst, args.every)
    for name, rows in sizes.items():
        print(f"{name}: {rows:,} rows (every {args.every})")
    print(f"written to {args.dst}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
