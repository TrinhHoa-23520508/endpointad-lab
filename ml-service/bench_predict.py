"""Đo độ trễ POST /predict (NFR-PERF-002, mục tiêu p95 < 200 ms cho lô 100 sự kiện).

Chạy:  python ml-service/bench_predict.py [--url http://localhost:8000] [--batch 100] [--runs 50]
Không có --url: chạy in-process trên artifact mới nhất trong ARTIFACT_DIR (mặc định artifacts/).
"""

from __future__ import annotations

import argparse
import statistics
import sys
import time
from pathlib import Path

SERVICE_ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(SERVICE_ROOT), str(SERVICE_ROOT.parent), str(SERVICE_ROOT / "tests")]

import httpx  # noqa: E402
from artifact_events import latest_run_dir, load_events  # noqa: E402

P95_TARGET_MS = 200.0


def _client(url: str | None, run_dir: Path):
    if url:
        return httpx.Client(base_url=url, timeout=10)
    from app.main import create_app
    from fastapi.testclient import TestClient
    from mlsvc_fixtures import make_settings

    return TestClient(create_app(make_settings(run_dir.parent, active_run_id=run_dir.name)))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url")
    parser.add_argument("--scenario", default="T1")
    parser.add_argument("--batch", type=int, default=100)
    parser.add_argument("--runs", type=int, default=50)
    args = parser.parse_args()
    run_dir = latest_run_dir()
    if run_dir is None:
        print("Không có artifact; chạy python -m pipeline.demo --out artifacts", file=sys.stderr)
        return 2
    track, events = load_events(run_dir, args.scenario)
    latencies: list[float] = []
    with _client(args.url, run_dir) as client:
        for i in range(args.runs + 3):
            start = (i * args.batch) % max(1, len(events) - args.batch)
            batch = events[start : start + args.batch]
            began = time.perf_counter()
            response = client.post("/predict", json={"track": track, "events": batch})
            elapsed_ms = (time.perf_counter() - began) * 1000
            response.raise_for_status()
            if i >= 3:
                latencies.append(elapsed_ms)
    latencies.sort()
    p95 = latencies[int(0.95 * (len(latencies) - 1))]
    print(
        f"run={run_dir.name} scenario={args.scenario} batch={args.batch} runs={args.runs} "
        f"p50={statistics.median(latencies):.1f}ms p95={p95:.1f}ms max={latencies[-1]:.1f}ms"
    )
    return 0 if p95 < P95_TARGET_MS else 1


if __name__ == "__main__":
    raise SystemExit(main())
