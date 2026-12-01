"""`python -m pipeline.data build`: dữ liệu thật → data/processed theo PROCESSED_DATA_CONTRACT (FR-DAT-001..011).

Thứ tự: cấu hình + ANON_KEY → checksum → track W (LMD-2023/ATLASv2) → chia thời gian → track L (BETH) →
mẫu EVTX → cấy T3 → báo cáo → ghi nguyên tử.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from pipeline.common.errors import DATA_SOURCE_MISSING, PipelineError
from pipeline.data import beth, evtx, lmd
from pipeline.data.anonymize import Anonymizer, anon_key_from_env
from pipeline.data.atlasv2 import load_atlasv2
from pipeline.data.bundle import ProcessedBundle, sha256_file, sha256_files, write_bundle
from pipeline.data.config import BenchConfig, load_config
from pipeline.data.events import drop_incomplete
from pipeline.data.inject import inject
from pipeline.data.reports import SourceInfo
from pipeline.data.split import host_split_report, hosts_overlap, split_by_time

log = logging.getLogger(__name__)

SOURCE_META: dict[str, tuple[str, str]] = {
    "beth": ("https://www.kaggle.com/datasets/katehighnam/beth-dataset", "Theo trang Kaggle (MAN-DATA-001 xác nhận)"),
    "lmd2023": (
        "https://github.com/ChristosSmiliotopoulos/Lateral-Movement-Dataset--LMD_Collections",
        "Theo repo tác giả (MAN-DATA-002 xác nhận)",
    ),
    "atlasv2": ("ATLASv2 (TBD-01)", "Theo trang phát hành ATLASv2"),
    "evtx_attack": ("https://github.com/sbousseaden/EVTX-ATTACK-SAMPLES", "Theo LICENSE trong repo"),
}


@dataclass
class LoadedSource:
    frame: pd.DataFrame
    info: SourceInfo


def verify_checksums(checksums: Path | None, raw_dir: Path) -> None:
    """Bảng 7 (DAT): tệp liệt kê trong CHECKSUMS.txt phải tồn tại và khớp SHA-256."""
    if checksums is None or not checksums.is_file():
        log.warning("Không có %s – bỏ qua kiểm checksum (chỉ tính hash)", checksums)
        return
    for line in checksums.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        expected, rel = line.split(maxsplit=1)
        path = raw_dir / rel.strip().lstrip("*")
        if not path.is_file():
            raise PipelineError(DATA_SOURCE_MISSING, f"thiếu tệp {path} (liệt kê trong {checksums.name})")
        if sha256_file(path).lower() != expected.lower():
            raise PipelineError(
                DATA_SOURCE_MISSING,
                f"checksum lệch: {path}",
                "Tải lại tệp theo DATA_GUIDE (MAN-DATA); không ghi đè benchmark cũ.",
            )


def _source_info(
    name: str, track: str, scenario: str, files: list[Path], rejected: dict[str, int], notes: list[str]
) -> SourceInfo:
    url, license_text = SOURCE_META[name]
    return SourceInfo(
        name,
        track,
        scenario,
        url,
        license_text,
        sha256_files(files) if files else None,
        tuple(p.name for p in files),
        rejected,
        tuple(notes),
    )


def load_track_w(cfg: BenchConfig, anonymizer: Anonymizer) -> LoadedSource:
    source_dir = cfg.raw_dir / cfg.track_w_source
    if cfg.track_w_source == "atlasv2":
        frame, rejected = load_atlasv2(source_dir, anonymizer)
    else:
        frame, rejected = lmd.load_lmd(source_dir, list(cfg.track_w_files), anonymizer)
    frame, missing = drop_incomplete(frame)
    files = sorted({p for pat in cfg.track_w_files for p in source_dir.glob(pat) if p.is_file()})
    notes = lmd.published_count_notes(frame) if cfg.track_w_source == "lmd2023" else []
    return LoadedSource(frame, _source_info(cfg.track_w_source, "W", "T1", files, rejected | missing, notes))


def load_track_l(cfg: BenchConfig, anonymizer: Anonymizer) -> LoadedSource:
    source_dir = cfg.raw_dir / beth.SOURCE
    frame, missing = drop_incomplete(beth.load_beth(source_dir, anonymizer, cfg.beth_anchor_utc))
    overlap = hosts_overlap(frame)
    notes = [f"ts = {cfg.beth_anchor_utc} + timestamp (giây tương đối) – mốc quy ước, không phải giờ thật."]
    if overlap:
        notes.append(f"{len(overlap)} host xuất hiện ở nhiều split gốc – xem leakage_report.")
    files = [source_dir / name for name in beth.BETH_FILES.values()]
    return LoadedSource(frame, _source_info(beth.SOURCE, "L", "T2", files, missing, notes))


def load_samples(cfg: BenchConfig, anonymizer: Anonymizer, allowed_ids: set[str]) -> tuple[pd.DataFrame, SourceInfo]:
    source_dir = cfg.raw_dir / evtx.SOURCE
    table = evtx.load_technique_map(cfg.technique_map)
    samples, skipped = evtx.load_evtx_samples(source_dir, table, anonymizer, allowed_ids)
    used = [source_dir / f for f in table["sample_file"] if f not in skipped]
    notes = ["Bảng ánh xạ technique là BẢN NHÁP – chưa duyệt (TBD-03)."]
    notes += [f"Bỏ qua mẫu lỗi/thiếu: {name}" for name in skipped]
    return samples, _source_info(evtx.SOURCE, "W", "T3", used, {}, notes)


def run_build(config_path: Path) -> dict[str, object]:
    cfg = load_config(config_path)
    anonymizer = Anonymizer(anon_key_from_env())
    verify_checksums(cfg.checksums, cfg.raw_dir)
    track_w = load_track_w(cfg, anonymizer)
    split_w = split_by_time(track_w.frame, cfg.ratios, cfg.split_fallback, cfg.split_blocks)
    track_l = load_track_l(cfg, anonymizer)
    allowed_ids = set(track_w.frame["event_code"].dropna().unique())
    samples, evtx_info = load_samples(cfg, anonymizer, allowed_ids)
    injected = inject(samples, split_w.frame, cfg.inject)
    sources = [track_w.info, track_l.info, evtx_info]
    bundle = ProcessedBundle(
        track_w=split_w.frame,
        track_l=track_l.frame,
        injected=injected.events,
        attack_samples=samples,
        split_report={"T1": split_w.report, "T2": host_split_report(track_l.frame)},
        sources=sources,
        data_sha256={s.source_dataset: s.sha256 for s in sources if s.sha256},
        synthetic=False,
        seed=cfg.seed,
        excluded_techniques=injected.excluded,
    )
    return write_bundle(bundle, cfg.out_dir)
