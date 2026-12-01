"""Ghi bộ dữ liệu đã xử lý theo PROCESSED_DATA_CONTRACT (nguyên tử: lỗi giữa chừng giữ nguyên đầu ra cũ)."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from pipeline.common.atomic import atomic_output_dir
from pipeline.data import leakage
from pipeline.data.attack import TECHNIQUES, build_attack_library, build_catalog
from pipeline.data.dedup import flag_dup_in_train, train_keys_of
from pipeline.data.events import finalize_events, sort_events, write_events
from pipeline.data.reports import SourceInfo, bench_stats, datasheet

TRACK_W_FILE = "track_W.parquet"
TRACK_L_FILE = "track_L.parquet"
INJECTED_FILE = "injected_T3.parquet"
BENCH_DIR = "bench"


@dataclass
class ProcessedBundle:
    track_w: pd.DataFrame
    track_l: pd.DataFrame
    injected: pd.DataFrame
    attack_samples: pd.DataFrame
    split_report: dict[str, object]
    sources: list[SourceInfo]
    data_sha256: dict[str, str]
    synthetic: bool
    seed: int
    excluded_techniques: dict[str, str] = field(default_factory=dict)
    extra_techniques: set[str] = field(default_factory=set)


def _prepare(bundle: ProcessedBundle) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    track_w = sort_events(finalize_events(bundle.track_w))
    track_l = sort_events(finalize_events(bundle.track_l))
    injected = sort_events(finalize_events(bundle.injected))
    w_keys = train_keys_of(track_w)
    return (
        flag_dup_in_train(track_w, w_keys),
        flag_dup_in_train(track_l, train_keys_of(track_l)),
        flag_dup_in_train(injected, w_keys),
    )


def leakage_report(
    track_w: pd.DataFrame, track_l: pd.DataFrame, injected: pd.DataFrame, bundle: ProcessedBundle
) -> dict[str, object]:
    checks = [
        leakage.split_disjoint_check(track_w, track_l),
        leakage.uid_unique_check([track_w, track_l, injected]),
        leakage.injected_only_in_test_check(injected, track_w),
        leakage.technique_unseen_check(bundle.excluded_techniques, sorted(injected["attack_technique"].unique())),
        leakage.adversarial_check(track_w[track_w["split"] == "test"], injected, bundle.seed),
    ]
    verdict = leakage.verdict(checks)
    return {"checks": checks, "verdict": verdict, "leakage_flag": verdict == leakage.FAIL, "reviewed_by": None}


def write_bundle(bundle: ProcessedBundle, out_dir: Path) -> dict[str, object]:
    track_w, track_l, injected = _prepare(bundle)
    stats = bench_stats({"W": track_w, "L": track_l}, injected, bundle.sources, bundle.synthetic)
    report = leakage_report(track_w, track_l, injected, bundle)
    techniques = _all_techniques(track_w, injected, bundle)
    with atomic_output_dir(Path(out_dir)) as tmp:
        write_events(track_w, tmp / TRACK_W_FILE)
        write_events(track_l, tmp / TRACK_L_FILE)
        write_events(injected, tmp / INJECTED_FILE)
        bench = tmp / BENCH_DIR
        _write_json(bench / "bench_stats.json", stats)
        _write_json(bench / "leakage_report.json", report)
        _write_json(bench / "split_report.json", bundle.split_report)
        _write_json(bench / "attack_library.json", build_attack_library(bundle.attack_samples))
        _write_json(bench / "attack_catalog.json", build_catalog(techniques))
        _write_json(bench / "data_sha256.json", bundle.data_sha256)
        (bench / "datasheet.md").write_text(
            datasheet(stats, bundle.split_report, report, bundle.sources), encoding="utf-8"
        )
    return {
        "track_W": len(track_w),
        "track_L": len(track_l),
        "injected_T3": len(injected),
        "leakage_verdict": report["verdict"],
    }


def _all_techniques(track_w: pd.DataFrame, injected: pd.DataFrame, bundle: ProcessedBundle) -> set[str]:
    found = set(track_w["attack_technique"].dropna()) | set(injected["attack_technique"].dropna())
    return found | set(TECHNIQUES) | bundle.extra_techniques


def _write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_files(paths: list[Path]) -> str:
    combined = "".join(f"{p.name}:{sha256_file(p)}\n" for p in sorted(paths, key=lambda p: p.name))
    return hashlib.sha256(combined.encode()).hexdigest()
