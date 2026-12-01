"""CLI: `python -m pipeline.data build --config configs/bench.yaml` | `synth --out data/processed --seed 42`."""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path

from pipeline.common.errors import PipelineError

log = logging.getLogger("pipeline.data")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m pipeline.data", description="EndpointAD Lab – dữ liệu benchmark")
    sub = parser.add_subparsers(dest="command", required=True)
    build = sub.add_parser("build", help="Xây benchmark từ dữ liệu thật (FR-DAT-001..011)")
    build.add_argument("--config", type=Path, default=Path("configs/bench.yaml"))
    synth = sub.add_parser("synth", help="Sinh dữ liệu tổng hợp đúng PROCESSED_DATA_CONTRACT")
    synth.add_argument("--out", type=Path, default=Path("data/processed"))
    synth.add_argument("--seed", type=int, default=42)
    return parser


def _run(args: argparse.Namespace) -> dict[str, object]:
    if args.command == "synth":
        from pipeline.data.synth import run_synth

        return run_synth(args.out, args.seed)
    from pipeline.data.build import run_build

    return run_build(args.config)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    args = _parser().parse_args(argv)
    started = time.perf_counter()
    try:
        summary = _run(args)
    except PipelineError as err:
        log.error("%s: %s", err.code, err.message)
        if err.hint:
            log.error("Hướng sửa: %s", err.hint)
        log.error("Không ghi đè đầu ra cũ.")
        return err.exit_code
    summary["elapsed_seconds"] = round(time.perf_counter() - started, 1)
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
