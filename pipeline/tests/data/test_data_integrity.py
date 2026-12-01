"""Kiểm toàn vẹn benchmark tổng hợp theo PROCESSED_DATA_CONTRACT (BR-03, BR-05, BR-06)."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq

from pipeline.schema import EVENT_COLUMNS, FORBIDDEN_FEATURE_FIELDS


def _read(synth_dir: Path, name: str) -> pd.DataFrame:
    return pd.read_parquet(synth_dir / f"{name}.parquet")


def test_split_disjoint(synth_dir: Path) -> None:
    w = _read(synth_dir, "track_W")
    spans = w.groupby("split")["ts"].agg(["min", "max"])
    assert spans.loc["train", "max"] < spans.loc["val", "min"]
    assert spans.loc["val", "max"] < spans.loc["test", "min"]
    l_hosts = _read(synth_dir, "track_L").groupby("host_id")["split"].nunique()
    assert (l_hosts == 1).all()


def test_injected_only_in_test(synth_dir: Path) -> None:
    w, inj = _read(synth_dir, "track_W"), _read(synth_dir, "injected_T3")
    test = w[w["split"] == "test"]
    assert set(inj["split"]) == {"test"}
    assert set(inj["label_source"]) == {"injected"}
    assert set(inj["scenario"]) == {"T3"} and (inj["label"] == 1).all()
    assert inj["ts"].min() >= test["ts"].min() and inj["ts"].max() <= test["ts"].max()
    assert set(inj["host_id"]) <= set(test["host_id"])
    trainval_techniques = set(w.loc[w["split"] != "test", "attack_technique"].dropna())
    assert not set(inj["attack_technique"]) & trainval_techniques


def test_contract_sizes_and_positives(synth_dir: Path) -> None:
    w, lin, inj = _read(synth_dir, "track_W"), _read(synth_dir, "track_L"), _read(synth_dir, "injected_T3")
    assert 55_000 <= len(w) <= 65_000 and w["host_id"].nunique() == 8
    assert 0.02 <= w["label"].mean() <= 0.04
    assert w.groupby("split")["label"].sum().min() >= 30
    assert 38_000 <= len(lin) <= 42_000
    assert lin.loc[lin["split"].isin(["train", "val"]), "label"].sum() == 0
    assert lin.loc[lin["split"] == "test", "label"].sum() > 0
    assert 250 <= len(inj) <= 350 and inj["attack_technique"].nunique() >= 6


def test_columns_and_types(synth_dir: Path) -> None:
    schema = pq.read_schema(synth_dir / "track_W.parquet")
    assert list(schema.names[: len(EVENT_COLUMNS)]) == list(EVENT_COLUMNS)
    assert str(schema.field("ts").type) == "timestamp[ms, tz=UTC]"
    assert str(schema.field("label").type) == "int8"
    assert str(schema.field("num_args").type) == "int32"
    l_schema = pq.read_schema(synth_dir / "track_L.parquet")
    assert {"beth_pid_le2", "beth_ppid_le2", "beth_uid_lt1000", "beth_mnt_host"} <= set(l_schema.names)


def test_no_raw_identifier_columns(synth_dir: Path) -> None:
    raw_ids = FORBIDDEN_FEATURE_FIELDS - set(EVENT_COLUMNS) - {"source_file", "row_id", "dup_in_train"}
    for name in ("track_W", "track_L", "injected_T3"):
        assert not raw_ids & set(pq.read_schema(synth_dir / f"{name}.parquet").names)


def test_uid_unique_and_anonymized(synth_dir: Path) -> None:
    frames = [_read(synth_dir, n) for n in ("track_W", "track_L", "injected_T3")]
    uids = pd.concat([f["event_uid"] for f in frames])
    assert uids.is_unique and uids.str.fullmatch(r"[0-9a-f]{64}").all()
    hosts = pd.concat([f["host_id"] for f in frames])
    assert hosts.str.fullmatch(r"h_[0-9a-f]{8}").all()
    users = pd.concat([f["user"] for f in frames]).dropna()
    assert users.str.fullmatch(r"u_[0-9a-f]{8}").all()


def test_bench_files(synth_dir: Path) -> None:
    bench = synth_dir / "bench"
    stats = json.loads((bench / "bench_stats.json").read_text(encoding="utf-8"))
    assert stats["synthetic"] is True and stats["injected"]["n_events"] > 0
    leak = json.loads((bench / "leakage_report.json").read_text(encoding="utf-8"))
    assert leak["verdict"] in {"PASS", "WARN", "FAIL"} and leak["reviewed_by"] is None
    split = json.loads((bench / "split_report.json").read_text(encoding="utf-8"))
    assert split["T1"]["method"] == "time_60_20_20" and split["T2"]["method"] == "original_by_host"
    catalog = {c["technique_id"] for c in json.loads((bench / "attack_catalog.json").read_text(encoding="utf-8"))}
    library = json.loads((bench / "attack_library.json").read_text(encoding="utf-8"))
    assert {s["technique_id"] for s in library} <= catalog
    assert all(e["offset_ms"] >= 0 and "host_id" not in e for s in library for e in s["events"])
    inj = _read(synth_dir, "injected_T3")
    assert set(inj["attack_technique"]) <= catalog
    assert set(json.loads((bench / "data_sha256.json").read_text(encoding="utf-8"))) == {"synthetic"}
    assert "DỮ LIỆU DEMO TỔNG HỢP" in (bench / "datasheet.md").read_text(encoding="utf-8")


def test_dup_flag_only_on_test(synth_dir: Path) -> None:
    w = _read(synth_dir, "track_W")
    assert not w.loc[w["split"] != "test", "dup_in_train"].any()
    assert w.loc[w["split"] == "test", "dup_in_train"].any()


def test_synth_deterministic(synth_dir: Path, tmp_path: Path) -> None:
    from pipeline.data.synth import build_synthetic_bundle

    again = build_synthetic_bundle(42)
    first = _read(synth_dir, "injected_T3")
    assert sorted(again.injected["event_uid"]) == sorted(first["event_uid"])
