"""CLI: `python -m pipeline.models run|export --config configs/exp.yaml [--out artifacts/]`."""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import UTC, datetime
from pathlib import Path

from pipeline.common.errors import PipelineError
from pipeline.models.config import load_config
from pipeline.models.export import latest_run_dir, package
from pipeline.models.runner import run_experiment


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m pipeline.models")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="huấn luyện + hiệu chỉnh + đánh giá + giải thích, ghi vào work_dir/<run_id>")
    run.add_argument("--config", required=True, type=Path)
    export = sub.add_parser("export", help="chép run mới nhất (hoặc --run-id) vào --out + tar.gz + sha256")
    export.add_argument("--config", required=True, type=Path)
    export.add_argument("--out", required=True, type=Path)
    export.add_argument("--run-id", default=None)
    return parser


def _utf8_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def main(argv: list[str] | None = None) -> int:
    _utf8_console()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    args = _parser().parse_args(argv)
    try:
        cfg = load_config(args.config)
        if args.command == "run":
            path = run_experiment(cfg, datetime.now(UTC))
            print(f"RUN_DIR={path}")
            return 0
        target, digest = package(latest_run_dir(cfg.work_dir, args.run_id), args.out)
        print(f"ARTIFACT={target}\nSHA256={digest}")
        return 0
    except PipelineError as exc:
        print(f"{exc.code}: {exc.message}", file=sys.stderr)
        if exc.hint:
            print(f"Hướng dẫn: {exc.hint}", file=sys.stderr)
        return exc.exit_code


if __name__ == "__main__":
    sys.exit(main())
