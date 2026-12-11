"""online_seed: auto – chọn seed chỉ theo validation, hòa ưu tiên 42."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np

from pipeline.models.config import _build
from pipeline.models.select import choose_online_seed, seed_scores


def _run(val_labels: list[int], ens_by_seed: dict[int, list[float]]) -> SimpleNamespace:
    seeds = {s: SimpleNamespace(ens_val=np.array(v)) for s, v in ens_by_seed.items()}
    return SimpleNamespace(val_labels=np.array(val_labels), seeds=seeds)


def test_best_validation_seed_wins() -> None:
    runs = {
        "W": _run([0, 0, 1, 1], {13: [0.9, 0.8, 0.1, 0.2], 42: [0.5, 0.5, 0.5, 0.5], 2026: [0.1, 0.2, 0.9, 0.8]}),
        "L": _run([0, 0, 0, 0], {13: [0.1] * 4, 42: [0.1] * 4, 2026: [0.1] * 4}),  # không dương → bỏ qua
    }
    scores = seed_scores(runs)
    assert scores[2026] == 1.0
    assert choose_online_seed(scores, (13, 42, 2026)) == 2026


def test_tie_and_no_positive_prefer_42() -> None:
    assert choose_online_seed({13: 0.7, 42: 0.7, 2026: 0.5}, (13, 42, 2026)) == 42
    assert choose_online_seed({13: None, 42: None}, (13, 42)) == 42
    assert choose_online_seed({13: None}, (13,)) == 13


def test_config_accepts_auto() -> None:
    cfg = _build({"data_dir": "d", "work_dir": "w", "online_seed": "auto"})
    assert cfg.online_seed is None
    assert _build({"data_dir": "d", "work_dir": "w"}).online_seed == 42


def test_spilled_candidates_round_trip(tmp_path) -> None:
    from pipeline.models.train import TrackRun

    run = TrackRun("W", "P1", None, None, np.zeros(1), {})
    run.keep(13).classic["iforest"] = {"seed": 13}
    run.spill(13, tmp_path)
    run.keep(42).classic["iforest"] = {"seed": 42}
    run.spill(42, tmp_path)
    assert run.candidates == {} and len(list(tmp_path.iterdir())) == 2
    run.use_online_seed(13)
    assert run.online.classic["iforest"] == {"seed": 13}
    assert list(tmp_path.iterdir()) == []
