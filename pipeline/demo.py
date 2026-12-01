"""Artifact demo tổng hợp: `python -m pipeline.demo --out artifacts` (synth → run → export, run_id ...-demo000)."""

from __future__ import annotations

import argparse
import logging
import sys
import time
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from pipeline.common.errors import PipelineError
from pipeline.models.config import load_config
from pipeline.models.export import package
from pipeline.models.runner import run_experiment

DEFAULT_CONFIG = Path("configs/exp.demo.yaml")
DEMO_SEED = 42

log = logging.getLogger("pipeline.demo")


def _synth(data_dir: Path) -> None:
    from pipeline.data.synth import run_synth

    log.info("sinh dữ liệu tổng hợp vào %s (seed %d)", data_dir, DEMO_SEED)
    run_synth(data_dir, DEMO_SEED)


def _utf8_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def main(argv: list[str] | None = None) -> int:
    _utf8_console()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    parser = argparse.ArgumentParser(prog="python -m pipeline.demo")
    parser.add_argument("--out", type=Path, default=Path("artifacts"))
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--skip-synth", action="store_true", help="dùng lại data_dir đã có")
    args = parser.parse_args(argv)
    start = time.perf_counter()
    try:
        cfg = replace(load_config(args.config), synthetic=True)
        if not args.skip_synth:
            _synth(cfg.data_dir)
        run_dir = run_experiment(cfg, datetime.now(UTC))
        target, digest = package(run_dir, args.out)
    except PipelineError as exc:
        print(f"{exc.code}: {exc.message}", file=sys.stderr)
        if exc.hint:
            print(f"Hướng dẫn: {exc.hint}", file=sys.stderr)
        return exc.exit_code
    print(f"ARTIFACT={target}\nRUN_ID={target.name}\nSHA256={digest}\nELAPSED_S={time.perf_counter() - start:.0f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
