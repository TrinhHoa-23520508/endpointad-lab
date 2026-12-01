"""Chọn seed trực tuyến (`online_seed: auto`): seed có ensemble tốt nhất trên VALIDATION, không bao giờ nhìn test.

Điểm chọn = trung bình AUC-PR validation của ensemble trên các track có nhãn dương ở val (track L/BETH không có
dương ở val nên không tham gia). Hòa → ưu tiên ONLINE_SEED (42), rồi theo thứ tự `seeds`.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping, Sequence

import numpy as np
from sklearn.metrics import average_precision_score

from pipeline.models.train import TrackRun
from pipeline.schema import ONLINE_SEED

log = logging.getLogger(__name__)
TIE_TOLERANCE = 1e-6


def seed_scores(runs: Mapping[str, TrackRun]) -> dict[int, float | None]:
    """AUC-PR validation trung bình của ensemble theo seed; None nếu không track nào có dương ở val."""
    per_seed: dict[int, list[float]] = {}
    for run in runs.values():
        labels = np.asarray(run.val_labels)
        if labels.sum() == 0 or labels.sum() == len(labels):
            continue
        for seed, seed_run in run.seeds.items():
            if seed_run.ens_val is None:
                continue
            scores = np.nan_to_num(np.asarray(seed_run.ens_val, dtype=float), nan=0.0)
            per_seed.setdefault(seed, []).append(float(average_precision_score(labels, scores)))
    seeds = {s for run in runs.values() for s in run.seeds}
    return {s: (float(np.mean(per_seed[s])) if per_seed.get(s) else None) for s in sorted(seeds)}


def choose_online_seed(scores: Mapping[int, float | None], seeds: Sequence[int]) -> int:
    preference = [ONLINE_SEED] + [s for s in seeds if s != ONLINE_SEED] if ONLINE_SEED in seeds else list(seeds)
    valued = {s: v for s, v in scores.items() if v is not None}
    if not valued:
        return preference[0]
    best = max(valued.values())
    return next(s for s in preference if s in valued and valued[s] >= best - TIE_TOLERANCE)


def apply_online_seed(runs: Mapping[str, TrackRun], seeds: Sequence[int]) -> tuple[int, str]:
    """Chọn seed, chốt mô hình trực tuyến của mọi track về seed đó; trả (seed, ghi chú cho manifest)."""
    scores = seed_scores(runs)
    seed = choose_online_seed(scores, seeds)
    for run in runs.values():
        run.use_online_seed(seed)
    shown = ", ".join(f"{s}: {'N/A' if v is None else f'{v:.4f}'}" for s, v in scores.items())
    note = f"online_seed=auto → chọn seed {seed} theo AUC-PR validation của ensemble ({shown})."
    log.info(note)
    return seed, note
