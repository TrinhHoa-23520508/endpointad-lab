"""Vẽ ROC/PR PNG từ `curves/*.csv` của artifact: `python tools/make_figures.py artifacts/<run_id> [--out figures/]`.

Không có matplotlib → in SKIP và thoát 0 (hình là phụ trợ cho báo cáo).
"""

from __future__ import annotations

import argparse
import csv
import sys
from collections import defaultdict
from pathlib import Path


def _read(path: Path) -> tuple[list[float], list[float]]:
    with path.open(encoding="utf-8") as fh:
        rows = list(csv.reader(fh))[1:]
    return [float(r[0]) for r in rows], [float(r[1]) for r in rows]


def _utf8_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def main(argv: list[str] | None = None) -> int:
    _utf8_console()
    parser = argparse.ArgumentParser(description="Vẽ đường ROC/PR từ artifact")
    parser.add_argument("artifact_dir", type=Path)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("SKIP: chưa cài matplotlib (pip install matplotlib)")
        return 0
    out = args.out or args.artifact_dir / "figures"
    out.mkdir(parents=True, exist_ok=True)
    groups: dict[tuple[str, str], list[Path]] = defaultdict(list)
    for path in sorted((args.artifact_dir / "curves").glob("*.csv")):
        scenario, rest = path.stem.split("_", 1)
        groups[(scenario, rest.rsplit("_", 1)[1])].append(path)
    for (scenario, kind), paths in sorted(groups.items()):
        fig, ax = plt.subplots(figsize=(5, 4.5))
        for path in paths:
            x, y = _read(path)
            ax.plot(x, y, label=path.stem.split("_", 1)[1].rsplit("_", 1)[0], linewidth=1.4)
        if kind == "roc":
            ax.plot([0, 1], [0, 1], color="0.7", linestyle="--", linewidth=0.8)
            ax.set_xlabel("FPR")
            ax.set_ylabel("TPR")
        else:
            ax.set_xlabel("Recall")
            ax.set_ylabel("Precision")
        ax.set_title(f"{scenario} – {kind.upper()} (seed 42)")
        ax.legend(fontsize=8)
        fig.tight_layout()
        fig.savefig(out / f"{scenario}_{kind}.png", dpi=150)
        plt.close(fig)
        print(f"WROTE {out / f'{scenario}_{kind}.png'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
