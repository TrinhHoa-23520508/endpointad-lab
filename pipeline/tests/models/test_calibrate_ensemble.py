"""FR-MDL-004/005, BR-04: ECDF, ngưỡng, ensemble; hiệu chỉnh không đọc test."""

from __future__ import annotations

import inspect
from dataclasses import replace

import numpy as np

from pipeline.models import calibrate, ensemble
from pipeline.models.config import ExpConfig
from pipeline.models.data_io import load_tracks
from pipeline.models.train import train_track


def test_ecdf_normalize_contract() -> None:
    q = calibrate.fit_ecdf(np.arange(1000, dtype=float))
    assert len(q) == 1001
    norm = calibrate.ecdf_normalize([-1.0, 499.5, 1e9, np.nan], q)
    assert norm[0] == 0.0 and norm[2] == 1.0 and np.isnan(norm[3])
    assert norm[1] == np.searchsorted(q, 499.5, side="right") / 1001


def test_ecdf_normalize_ignores_ulp_noise_on_quantile_boundary() -> None:
    q = calibrate.fit_ecdf(np.linspace(0.0, 3.0, 5000))
    on_boundary = q[500]
    noisy = np.array([on_boundary, np.nextafter(on_boundary, -np.inf), np.nextafter(on_boundary, np.inf)])
    norm = calibrate.ecdf_normalize(noisy, q)
    assert norm[0] == norm[1] == norm[2]


def test_p1_tau_maximizes_f1_and_p2_uses_negative_quantile() -> None:
    labels = np.array([0] * 90 + [1] * 10)
    scores = np.r_[np.linspace(0, 0.8, 90), np.full(10, 0.95)]
    assert calibrate.choose_tau(scores, labels, "P1").tau == 0.95
    p2 = calibrate.choose_tau(scores, labels, "P2", 0.99)
    assert p2.tau == np.quantile(scores[:90], 0.99)


def test_combine_renormalizes_missing_and_zero_weights() -> None:
    norms = {"a": np.array([1.0, 1.0]), "b": np.array([0.0, np.nan])}
    out = ensemble.combine(norms, {"a": 0.25, "b": 0.75})
    np.testing.assert_allclose(out, [0.25, 1.0])
    uniform = ensemble.combine({"a": np.array([1.0]), "b": np.array([0.0])}, {"a": 0.0, "b": 0.0})
    np.testing.assert_allclose(uniform, [0.5])


def test_weight_grid_sums_to_one() -> None:
    grid = ensemble.weight_grid(["a", "b", "c"], (0.0, 0.25, 0.5, 0.75, 1.0))
    assert len(grid) == 15
    assert all(abs(sum(w.values()) - 1.0) < 1e-12 for w in grid)


def test_calibrate_signatures_take_validation_only() -> None:
    for fn in (calibrate.fit_ecdf, calibrate.choose_tau, ensemble.search_weights):
        assert not [p for p in inspect.signature(fn).parameters if "test" in p]


def test_calibrate_does_not_read_test(exp_config: ExpConfig) -> None:
    models = {**exp_config.models, "deeplog": {"enabled": False}, "lstm_sup": {"enabled": False}}
    cfg = replace(exp_config, seeds=(42,), models=models)
    data = load_tracks(cfg.data_dir)["W"]
    clean = train_track(data, cfg).seeds[42]
    poisoned_scenarios = {
        name: frame.assign(label=1 - frame["label"], command_line="poison " + frame["command_line"].fillna(""))
        for name, frame in data.scenarios.items()
    }
    poisoned = train_track(replace(data, scenarios=poisoned_scenarios), cfg).seeds[42]
    assert clean.weights == poisoned.weights
    assert clean.ens_tau == poisoned.ens_tau
    for model_id in clean.ok_models():
        assert clean.outcomes[model_id].tau == poisoned.outcomes[model_id].tau
        np.testing.assert_array_equal(clean.outcomes[model_id].quantiles, poisoned.outcomes[model_id].quantiles)
