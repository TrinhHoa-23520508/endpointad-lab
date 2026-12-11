"""Điều phối `run`: đọc dữ liệu → huấn luyện/hiệu chỉnh → đánh giá → giải thích → ghi run vào work_dir."""

from __future__ import annotations

import json
import logging
import time
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from pipeline.models import sequence as seq
from pipeline.models.config import ExpConfig
from pipeline.models.data_io import load_tracks
from pipeline.models.export import build_artifact, git_short, make_run_id
from pipeline.models.select import apply_online_seed
from pipeline.models.train import TrackRun, remove_spill_dirs, train_track
from pipeline.xai.attack import AttackMapper, load_rules_file
from pipeline.xai.precompute import precompute

log = logging.getLogger(__name__)

STANDARD_DEVIATIONS = (
    "Điểm mô hình chuỗi là nhân quả (chỉ key quá khứ cùng host, bộ đệm 50) để khớp chấm điểm trực tuyến; "
    "sự kiện chưa đủ lịch sử không có điểm chuỗi và bị loại khỏi metric của mô hình đó.",
    "Metric và đường cong tính trên score_norm (ECDF validation).",
)


def run_experiment(cfg: ExpConfig, now: datetime) -> Path:
    start = time.perf_counter()
    tracks = load_tracks(cfg.data_dir)
    runs: dict[str, TrackRun] = {}
    for track, data in tracks.items():
        log.info("== track %s: train %d / val %d", track, len(data.train), len(data.val))
        runs[track] = train_track(data, cfg)
    selection_notes: list[str] = []
    if cfg.online_seed is None:
        seed, note = apply_online_seed(runs, cfg.seeds)
        cfg = replace(cfg, online_seed=seed)
        selection_notes.append(note)
    remove_spill_dirs(cfg.work_dir)
    catalog_path = cfg.data_dir / "bench" / "attack_catalog.json"
    rules = load_rules_file(Path(cfg.xai.attack_rules), cfg.xai.include_draft_rules)
    catalog = json.loads(catalog_path.read_text(encoding="utf-8")) if catalog_path.is_file() else _default_catalog()
    xai = precompute(runs, cfg, AttackMapper(rules, catalog))
    run_id = make_run_id(now, git_short(cfg))
    out = build_artifact(cfg.work_dir, run_id, now, runs, cfg, xai, rules, _deviations(cfg, runs) + selection_notes)
    log.info("run %s xong sau %.1fs → %s", run_id, time.perf_counter() - start, out)
    return out


def _default_catalog() -> list[dict[str, str]]:
    try:
        from pipeline.data.attack import TECHNIQUES
    except ImportError:
        return []
    return [t.catalog_entry() for t in TECHNIQUES.values()]


def _deviations(cfg: ExpConfig, runs: dict[str, TrackRun]) -> list[str]:
    notes = list(STANDARD_DEVIATIONS) + list(cfg.notes)
    if not seq.TORCH_AVAILABLE:
        notes.append("torch không có: deeplog/lstm_sup N/A (TORCH_UNAVAILABLE).")
    if cfg.xai.include_draft_rules:
        notes.append("Luật ATT&CK nháp chưa duyệt (MAN-REV) được dùng cho ứng viên LOW (xai.include_draft_rules=true).")
    if len(cfg.seeds) < 3:
        notes.append(f"Chỉ chạy {len(cfg.seeds)} seed {list(cfg.seeds)} (phương án dự phòng n_seeds).")
    for track, run in runs.items():
        for seed, seed_run in run.seeds.items():
            for model_id, outcome in seed_run.outcomes.items():
                if outcome.note:
                    notes.append(f"{track}/{model_id} seed {seed}: {outcome.note} (dùng checkpoint tốt nhất).")
    return notes
