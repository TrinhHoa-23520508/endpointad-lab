"""Test đơn vị: loader BETH/LMD/EVTX, ánh xạ Sysmon, ẩn danh, event_uid, chia tập, cấy, luật, mã lỗi."""

from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from pipeline.common.atomic import atomic_output_dir
from pipeline.common.errors import (
    CONFIG_INVALID,
    DATA_SCHEMA_MISMATCH,
    DATA_SOURCE_MISSING,
    INJECTION_TECHNIQUE_SEEN,
    SPLIT_INFEASIBLE,
    PipelineError,
)
from pipeline.data.anonymize import Anonymizer, anon_key_from_env
from pipeline.data.attack_rules import load_rules, match_rules
from pipeline.data.beth import load_beth
from pipeline.data.events import drop_incomplete, event_uid
from pipeline.data.evtx import parse_record_xml, sample_id_of
from pipeline.data.inject import InjectConfig, inject
from pipeline.data.lmd import load_lmd, map_lmd_frame, normalize_label
from pipeline.data.split import split_by_time
from pipeline.data.sysmon import map_sysmon
from pipeline.tests.data.data_fixtures import lmd_frame

REPO = Path(__file__).resolve().parents[3]


def test_event_uid_formula() -> None:
    expected = hashlib.sha256(b"beth|labelled_testing_data.csv|7").hexdigest()
    assert event_uid("beth", "labelled_testing_data.csv", 7) == expected


def test_anonymizer_is_keyed_hmac(anonymizer: Anonymizer) -> None:
    token = anonymizer.token("WS-01", "h_")
    assert token.startswith("h_") and len(token) == 10 and token == anonymizer.token("WS-01", "h_")
    assert token != Anonymizer("other-key").token("WS-01", "h_")


def test_missing_anon_key_is_config_invalid() -> None:
    with pytest.raises(PipelineError) as err:
        anon_key_from_env({})
    assert err.value.code == CONFIG_INVALID


def test_beth_loader_maps_fields(beth_dir: Path, anonymizer: Anonymizer) -> None:
    df = load_beth(beth_dir, anonymizer)
    assert set(df["split"]) == {"train", "val", "test"}
    assert df.groupby("host_id")["split"].nunique().max() == 1
    assert df.loc[df["split"] == "test", "label"].sum() == 4
    assert set(df["event_category"]) == {"file", "network"}
    assert {"/etc/passwd", "10.1.2.3:443"} <= set(df["target"].dropna())
    assert set(df["outcome"]) == {"negative", "positive"}
    assert df["beth_pid_le2"].sum() == 3 and df["beth_mnt_host"].all()
    assert df["parent_process_name"].iloc[1] == "bash" or df["parent_process_name"].iloc[1] is None
    assert set(df["label_class"]) == {"benign", "evil"}


def test_beth_missing_file(beth_dir: Path, anonymizer: Anonymizer) -> None:
    (beth_dir / "labelled_validation_data.csv").unlink()
    with pytest.raises(PipelineError) as err:
        load_beth(beth_dir, anonymizer)
    assert err.value.code == DATA_SOURCE_MISSING


def test_beth_schema_mismatch(beth_dir: Path, anonymizer: Anonymizer) -> None:
    path = beth_dir / "labelled_training_data.csv"
    pd.read_csv(path).drop(columns=["evil"]).to_csv(path, index=False)
    with pytest.raises(PipelineError) as err:
        load_beth(beth_dir, anonymizer)
    assert err.value.code == DATA_SCHEMA_MISMATCH


def test_sysmon_mapping_table77(anonymizer: Anonymizer) -> None:
    raw = pd.DataFrame(
        {
            "EventID": ["1", "3", "10", "13", "22"],
            "UtcTime": ["2023-01-01 00:00:00.000"] * 5,
            "Computer": ["PC"] * 5,
            "Image": [r"C:\x\cmd.exe", r"C:\x\a.exe", None, r"C:\x\reg.exe", r"C:\x\b.exe"],
            "SourceImage": [None, None, r"C:\x\procdump.exe", None, None],
            "CommandLine": ["cmd.exe /c whoami", None, None, None, None],
            "DestinationIp": [None, "10.0.0.1", None, None, None],
            "DestinationPort": [None, "445", None, None, None],
            "TargetImage": [None, None, r"C:\Windows\lsass.exe", None, None],
            "TargetObject": [None, None, None, r"HKLM\Run\x", None],
            "QueryName": [None, None, None, None, "evil.com"],
        }
    )
    df = map_sysmon(raw, "lmd2023", "f.csv", anonymizer)
    assert list(df["event_category"]) == ["process", "network", "process", "registry", "dns"]
    assert list(df["target"]) == [None, "10.0.0.1:445", r"C:\Windows\lsass.exe", r"HKLM\Run\x", "evil.com"]
    assert df["process_name"].iloc[2] == "procdump.exe" and df["num_args"].iloc[0] == 3
    assert "PC" not in df["raw_message"].iloc[0]


def test_lmd_label_variants_and_rejects(anonymizer: Anonymizer) -> None:
    assert [normalize_label(v) for v in ["Normal", "eors", "EoHT ", "weird"]] == ["Normal", "EoRS", "EoHT", None]
    raw = lmd_frame(20)
    raw.loc[3, "Class"] = "weird"
    df, unknown = map_lmd_frame(raw, "lmd.csv", anonymizer)
    assert unknown == 1 and len(df) == 19
    assert set(df.loc[df["label"] == 1, "attack_technique"]) == {"T1210", "T1550.002"}
    assert (df.loc[df["label"] == 0, "attack_technique"].isna()).all()


def test_lmd_missing_label_column(anonymizer: Anonymizer) -> None:
    with pytest.raises(PipelineError) as err:
        map_lmd_frame(lmd_frame(5).drop(columns=["Class"]), "x.csv", anonymizer)
    assert err.value.code == DATA_SCHEMA_MISMATCH


def test_lmd_missing_source(tmp_path: Path, anonymizer: Anonymizer) -> None:
    with pytest.raises(PipelineError) as err:
        load_lmd(tmp_path, ["*.csv"], anonymizer)
    assert err.value.code == DATA_SOURCE_MISSING


def test_drop_incomplete_counts(anonymizer: Anonymizer) -> None:
    raw = lmd_frame(10)
    raw.loc[2, "Computer"] = None
    df, _ = map_lmd_frame(raw, "x.csv", anonymizer)
    kept, rejected = drop_incomplete(df)
    assert len(kept) == 9 and rejected == {"missing_host_id": 1}


def test_split_chronological(anonymizer: Anonymizer) -> None:
    df, _ = map_lmd_frame(lmd_frame(300), "x.csv", anonymizer)
    result = split_by_time(df)
    counts = result.frame["split"].value_counts()
    assert counts["train"] == 180 and counts["val"] == 60 and counts["test"] == 60
    assert result.report["policy"] == "chronological"


def test_split_falls_back_to_time_blocks(anonymizer: Anonymizer) -> None:
    df, _ = map_lmd_frame(lmd_frame(300), "x.csv", anonymizer)
    df["label"] = np.where(np.arange(len(df)) < 120, df["label"], 0).astype("int8")
    df.loc[df.index[200:210], "label"] = 1
    result = split_by_time(df)
    assert result.report["policy"] == "time_blocks"
    assert result.frame.groupby("split")["label"].sum().min() > 0


def test_split_infeasible(anonymizer: Anonymizer) -> None:
    df, _ = map_lmd_frame(lmd_frame(50), "x.csv", anonymizer)
    with pytest.raises(PipelineError) as err:
        split_by_time(df.assign(label=0))
    assert err.value.code == SPLIT_INFEASIBLE


def _samples(anonymizer: Anonymizer, technique: str) -> pd.DataFrame:
    raw = pd.DataFrame(
        {
            "EventID": ["1", "10"],
            "UtcTime": ["2019-01-01 10:00:00", "2019-01-01 10:00:05"],
            "Computer": ["VICTIM"] * 2,
            "User": ["V\\x", None],
            "Image": [r"C:\p.exe", None],
            "SourceImage": [None, r"C:\p.exe"],
            "TargetImage": [None, r"C:\Windows\lsass.exe"],
        }
    )
    return map_sysmon(raw, "evtx_attack", "s.evtx", anonymizer).assign(sample_id="s", attack_technique=technique)


def test_inject_places_in_test_and_rejects_seen(anonymizer: Anonymizer) -> None:
    df, _ = map_lmd_frame(lmd_frame(300), "x.csv", anonymizer)
    track_w = split_by_time(df).frame
    result = inject(_samples(anonymizer, "T1003.001"), track_w, InjectConfig(repeats=3))
    test = track_w[track_w["split"] == "test"]
    assert len(result.events) == 6 and result.events["event_uid"].is_unique
    assert result.events["ts"].between(test["ts"].min(), test["ts"].max()).all()
    assert set(result.events["host_id"]) <= set(test["host_id"])
    with pytest.raises(PipelineError) as err:
        inject(_samples(anonymizer, "T1210"), track_w, InjectConfig())
    assert err.value.code == INJECTION_TECHNIQUE_SEEN


def test_evtx_record_parsing() -> None:
    xml = (
        '<Event xmlns="http://schemas.microsoft.com/win/2004/08/events/event"><System><EventID>10</EventID>'
        '<TimeCreated SystemTime="2019-03-01 10:00:00.123456"/><EventRecordID>42</EventRecordID>'
        "<Channel>Microsoft-Windows-Sysmon/Operational</Channel><Computer>PC1</Computer></System>"
        '<EventData><Data Name="SourceImage">C:\\a\\mimikatz.exe</Data>'
        '<Data Name="TargetImage">C:\\Windows\\system32\\lsass.exe</Data></EventData></Event>'
    )
    rec = parse_record_xml(xml)
    assert rec["EventID"] == "10" and rec["EventRecordID"] == "42" and rec["TargetImage"].endswith("lsass.exe")
    assert parse_record_xml(xml.replace("Microsoft-Windows-Sysmon/Operational", "Security")) is None
    assert sample_id_of("Credential Access/CA_Mimikatz.evtx") == "evtx_ca_mimikatz"


def test_attack_rules_match() -> None:
    rules = load_rules(REPO / "configs" / "attack_rules.yaml")
    assert rules and not any(r.approved for r in rules)
    df = pd.DataFrame(
        {
            "event_uid": ["a", "b", "c"],
            "event_code": ["10", "10", "1"],
            "process_name": ["procdump64.exe", "svchost.exe", "powershell.exe"],
            "target": [r"C:\Windows\system32\lsass.exe", r"C:\Windows\system32\lsass.exe", None],
            "command_line": [None, None, "powershell.exe -nop -enc AAAA"],
        }
    )
    hits = match_rules(df, rules)
    assert set(zip(hits["event_uid"], hits["technique_id"], strict=True)) == {("a", "T1003.001"), ("c", "T1059.001")}


def test_atomic_dir_keeps_previous_on_failure(tmp_path: Path) -> None:
    out = tmp_path / "processed"
    out.mkdir()
    (out / "old.txt").write_text("old", encoding="utf-8")
    with pytest.raises(RuntimeError), atomic_output_dir(out) as tmp:
        (tmp / "new.txt").write_text("new", encoding="utf-8")
        raise RuntimeError("boom")
    assert (out / "old.txt").exists() and not (out / "new.txt").exists()
    with atomic_output_dir(out) as tmp:
        (tmp / "new.txt").write_text("new", encoding="utf-8")
    assert (out / "new.txt").exists() and not (out / "old.txt").exists()
