"""Test đầu-cuối `pipeline.data build` trên fixture nhỏ (EVTX giả lập bằng monkeypatch read_sample)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pandas as pd
import pytest

from pipeline.common.errors import CONFIG_INVALID, DATA_SOURCE_MISSING, EXIT_CODES, PipelineError
from pipeline.data import evtx
from pipeline.data.__main__ import main
from pipeline.data.build import run_build
from pipeline.tests.data.data_fixtures import lmd_frame

REPO = Path(__file__).resolve().parents[3]


def _fake_sample(path: Path) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "EventID": ["1", "10", "11"],
            "UtcTime": ["2019-05-01 10:00:00.000", "2019-05-01 10:00:02.000", "2019-05-01 10:00:04.000"],
            "Computer": ["VICTIM"] * 3,
            "EventRecordID": ["11", "12", "13"],
            "User": ["LAB\\v", None, "LAB\\v"],
            "Image": [r"C:\t\procdump64.exe", None, r"C:\t\procdump64.exe"],
            "SourceImage": [None, r"C:\t\procdump64.exe", None],
            "CommandLine": ["procdump64.exe -ma lsass.exe out.dmp", None, None],
            "TargetImage": [None, r"C:\Windows\system32\lsass.exe", None],
            "TargetFilename": [None, None, r"C:\t\out.dmp"],
        }
    )


@pytest.fixture
def workspace(tmp_path: Path, beth_dir: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    raw = tmp_path / "data" / "raw"
    shutil.copytree(beth_dir, raw / "beth")
    (raw / "lmd2023").mkdir(parents=True)
    lmd_frame(400).to_csv(raw / "lmd2023" / "lmd.csv", index=False)
    (raw / "evtx_attack" / "Credential Access").mkdir(parents=True)
    (raw / "evtx_attack" / "Credential Access" / "a.evtx").write_bytes(b"fake")
    (tmp_path / "configs").mkdir()
    (tmp_path / "configs" / "map.csv").write_text(
        "sample_file,technique_id,include,status,reviewed_by\n"
        "Credential Access/a.evtx,T1003.001,yes,chưa duyệt,\n"
        "Credential Access/missing.evtx,T1059.001,yes,chưa duyệt,\n",
        encoding="utf-8",
    )
    config = (REPO / "configs" / "bench.yaml").read_text(encoding="utf-8")
    config = config.replace("configs/evtx_technique_map.csv", "configs/map.csv")
    config = config.replace("attack_rules: configs/attack_rules.yaml", "")
    (tmp_path / "configs" / "bench.yaml").write_text(config, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ANON_KEY", "test-key")
    monkeypatch.setattr(evtx, "read_sample", _fake_sample)
    return tmp_path


def test_build_end_to_end(workspace: Path) -> None:
    summary = run_build(Path("configs/bench.yaml"))
    out = workspace / "data" / "processed"
    w = pd.read_parquet(out / "track_W.parquet")
    lin = pd.read_parquet(out / "track_L.parquet")
    inj = pd.read_parquet(out / "injected_T3.parquet")
    assert summary["track_W"] == 400 and set(w["source_dataset"]) == {"lmd2023"}
    assert set(lin["source_dataset"]) == {"beth"} and lin["beth_pid_le2"].any()
    assert len(inj) == 9 and set(inj["attack_technique"]) == {"T1003.001"}
    assert set(inj["source_dataset"]) == {"evtx_attack"}
    sha = json.loads((out / "bench" / "data_sha256.json").read_text(encoding="utf-8"))
    assert set(sha) == {"lmd2023", "beth", "evtx_attack"}
    datasheet = (out / "bench" / "datasheet.md").read_text(encoding="utf-8")
    assert "missing.evtx" in datasheet and "DEMO" not in datasheet


def test_build_missing_anon_key(workspace: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ANON_KEY")
    with pytest.raises(PipelineError) as err:
        run_build(Path("configs/bench.yaml"))
    assert err.value.code == CONFIG_INVALID


def test_build_failure_keeps_previous_outputs(workspace: Path) -> None:
    out = workspace / "data" / "processed"
    out.mkdir(parents=True)
    (out / "track_W.parquet").write_bytes(b"previous")
    shutil.rmtree(workspace / "data" / "raw" / "lmd2023")
    assert main(["build", "--config", "configs/bench.yaml"]) == EXIT_CODES[DATA_SOURCE_MISSING]
    assert (out / "track_W.parquet").read_bytes() == b"previous"


def test_build_checksum_mismatch(workspace: Path) -> None:
    (workspace / "data" / "raw" / "CHECKSUMS.txt").write_text("00" * 32 + "  lmd2023/lmd.csv\n", encoding="utf-8")
    with pytest.raises(PipelineError) as err:
        run_build(Path("configs/bench.yaml"))
    assert err.value.code == DATA_SOURCE_MISSING


def test_invalid_config(workspace: Path) -> None:
    path = workspace / "configs" / "bench.yaml"
    path.write_text(path.read_text(encoding="utf-8").replace("seed: 42", "seed: 7"), encoding="utf-8")
    assert main(["build", "--config", str(path)]) == EXIT_CODES[CONFIG_INVALID]


def test_atlasv2_stub_is_explicit(workspace: Path) -> None:
    path = workspace / "configs" / "bench.yaml"
    path.write_text(path.read_text(encoding="utf-8").replace("source: lmd2023", "source: atlasv2"), encoding="utf-8")
    with pytest.raises(PipelineError) as err:
        run_build(path)
    assert err.value.code == CONFIG_INVALID and "TBD-01" in err.value.message
