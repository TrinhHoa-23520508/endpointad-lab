"""NFR-DAT-002: check that the Model comparison page shows exactly the numbers in the active artifact's metrics.json.

    python tools/check_dashboard_consistency.py artifacts/<run_id>
    python tools/check_dashboard_consistency.py artifacts/<run_id> --api http://localhost:8080 --password ...

Calls GET /api/v1/metrics for every scenario × variant (the endpoint behind the Model comparison page) and compares
each model's mean/std with metrics.json `aggregate`, rounded to 4 digits. N/A must stay N/A (BR-14).
Exit 0 = 100% of cells match, 1 = at least one mismatch. Standard library only (reuses scripts/import_artifact.py).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from import_artifact import Api, admin_password  # noqa: E402

DIGITS = 4
SCENARIOS = ("T1", "T2", "T3")
VARIANTS = ("full", "dedup")


def _rounded(value: Any) -> float | None:
    return None if value is None else round(float(value), DIGITS)


def expected_cells(aggregate: Iterable[Mapping[str, Any]], scenario: str, variant: str) -> dict[tuple[str, str], Any]:
    """(model_id, metric) → (mean, std) rounded, or None for N/A, from metrics.json aggregate."""
    cells: dict[tuple[str, str], Any] = {}
    for row in aggregate:
        if row.get("scenario") != scenario or row.get("variant", "full") != variant:
            continue
        for metric, stat in (row.get("metrics") or {}).items():
            mean = (stat or {}).get("mean")
            cells[(row["model_id"], metric)] = None if mean is None else (_rounded(mean), _rounded(stat.get("std")))
    return cells


def shown_cells(response: Mapping[str, Any]) -> dict[tuple[str, str], Any]:
    """Same shape from the API /metrics response that the dashboard renders."""
    cells: dict[tuple[str, str], Any] = {}
    for row in response.get("rows", []):
        for metric, stat in (row.get("metrics") or {}).items():
            mean = (stat or {}).get("mean")
            na = mean is None or (stat or {}).get("status") == "N/A"
            cells[(row["modelId"], metric)] = None if na else (_rounded(mean), _rounded(stat.get("std")))
    return cells


def compare(expected: Mapping[tuple[str, str], Any], shown: Mapping[tuple[str, str], Any]) -> list[str]:
    problems = []
    for key, want in sorted(expected.items()):
        if key not in shown:
            if want is not None:
                problems.append(f"{key[0]}/{key[1]}: missing on the dashboard (expected {want})")
            continue
        got = shown[key]
        if want is None or got is None:
            if (want is None) != (got is None):
                problems.append(f"{key[0]}/{key[1]}: expected {'N/A' if want is None else want}, shown {got or 'N/A'}")
            continue
        if want[0] != got[0] or (want[1] is not None and got[1] is not None and want[1] != got[1]):
            problems.append(f"{key[0]}/{key[1]}: expected {want}, shown {got}")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("artifact_dir", type=Path)
    parser.add_argument("--api", default="http://localhost:8080")
    parser.add_argument("--username", default="admin")
    parser.add_argument("--password")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")

    metrics = json.loads((args.artifact_dir / "metrics.json").read_text(encoding="utf-8"))
    api = Api(args.api)
    api.login(args.username, admin_password(args.password))
    status = api.call("GET", "/system/status")
    if status.get("activeRunId") != args.artifact_dir.name:
        print(f"FAIL active artifact is {status.get('activeRunId')}, not {args.artifact_dir.name}")
        return 1

    total, problems = 0, []
    for scenario in SCENARIOS:
        for variant in VARIANTS:
            expected = expected_cells(metrics["aggregate"], scenario, variant)
            if not expected:
                continue
            response = api.call("GET", f"/metrics?scenario={scenario}&variant={variant}")
            found = compare(expected, shown_cells(response))
            total += len(expected)
            problems += [f"{scenario}/{variant} {p}" for p in found]
    for p in problems:
        print("FAIL", p)
    matched = total - len(problems)
    print(f"RESULT: {'PASS' if not problems else 'FAIL'} ({matched}/{total} cells match to {DIGITS} digits)")
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
