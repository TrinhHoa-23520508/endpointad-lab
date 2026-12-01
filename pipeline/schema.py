"""Hằng số schema `endpoint_event` (DR-01) – nguồn duy nhất cho pipeline.data, pipeline.models, ml-service.

Xem docs/contracts/ARTIFACT_CONTRACT.md §5 và PROCESSED_DATA_CONTRACT.md.
"""

from __future__ import annotations

EVENT_COLUMNS: tuple[str, ...] = (
    "event_uid",
    "ts",
    "host_id",
    "os_family",
    "log_channel",
    "event_category",
    "event_code",
    "user",
    "process_name",
    "parent_process_name",
    "command_line",
    "target",
    "outcome",
    "num_args",
    "raw_message",
    "label",
    "label_class",
    "label_source",
    "attack_technique",
    "attack_tactic",
    "source_dataset",
    "split",
    "scenario",
    "track",
)

REQUIRED_COLUMNS: tuple[str, ...] = ("ts", "host_id", "os_family", "log_channel", "event_code")

# Cột chỉ có ở BETH (cờ dẫn xuất cho phép theo SRS 4.6)
BETH_FLAG_COLUMNS: tuple[str, ...] = ("beth_pid_le2", "beth_ppid_le2", "beth_uid_lt1000", "beth_mnt_host")

TRACE_COLUMNS: tuple[str, ...] = ("source_file", "row_id")

# BR-03: tuyệt đối không làm đặc trưng
FORBIDDEN_FEATURE_FIELDS: frozenset[str] = frozenset(
    {
        "event_uid",
        "host_id",
        "raw_message",
        "label",
        "label_class",
        "label_source",
        "attack_technique",
        "attack_tactic",
        "source_dataset",
        "split",
        "scenario",
        "track",
        "source_file",
        "row_id",
        "dup_in_train",
        "EventRecordID",
        "ProcessId",
        "ProcessGuid",
        "ParentProcessId",
        "ParentProcessGuid",
        "ThreadID",
        "LogonId",
        "LogonGuid",
        "processId",
        "threadId",
        "stackAddresses",
    }
)

TRACKS: tuple[str, ...] = ("W", "L")
SCENARIOS: tuple[str, ...] = ("T1", "T2", "T3")
SCENARIO_TRACK: dict[str, str] = {"T1": "W", "T2": "L", "T3": "W"}
SPLITS: tuple[str, ...] = ("train", "val", "test")
SEEDS: tuple[int, ...] = (13, 42, 2026)
ONLINE_SEED = 42
CONTRACT_VERSION = "1.0"

MODEL_IDS: tuple[str, ...] = ("iforest", "pca", "rf", "xgb", "deeplog", "lstm_sup", "ensemble")
SUPERVISED_MODELS: frozenset[str] = frozenset({"rf", "xgb", "lstm_sup"})

# Bảng 77 – Sysmon Event ID -> event_category
SYSMON_EVENT_CATEGORY: dict[str, str] = {
    "1": "process",
    "2": "file",
    "3": "network",
    "4": "system",
    "5": "process",
    "7": "process",
    "10": "process",
    "11": "file",
    "12": "registry",
    "13": "registry",
    "16": "system",
    "17": "process",
    "18": "process",
    "22": "dns",
    "23": "file",
    "255": "system",
}
