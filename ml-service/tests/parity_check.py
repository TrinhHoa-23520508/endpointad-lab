"""Kiểm khớp điểm trực tuyến với predictions/*.parquet không cần pytest (chạy được trong image ml).

docker run --rm -v ./artifacts:/artifacts:ro -v ./ml-service/tests:/srv/ml-service/tests:ro endpointad-ml \
    python tests/parity_check.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]

from app.artifact_store import default_scorer_loader  # noqa: E402
from artifact_events import find_mismatches, latest_run_dir, scenarios  # noqa: E402


def main() -> int:
    run_dir = latest_run_dir()
    if run_dir is None:
        print("Không có artifact", file=sys.stderr)
        return 2
    failed = False
    for scenario in scenarios(run_dir):
        count_delta, mismatches = find_mismatches(run_dir, scenario, default_scorer_loader)
        ok = count_delta == 0 and not mismatches
        failed |= not ok
        print(f"{'PARITY OK' if ok else 'PARITY FAIL'} run={run_dir.name} scenario={scenario} lệch={len(mismatches)}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
