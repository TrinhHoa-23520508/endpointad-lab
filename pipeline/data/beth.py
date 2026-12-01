"""FR-DAT-001: nạp BETH (3 tệp CSV gán nhãn, giữ split gốc theo host) → `endpoint_event` track L."""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

from pipeline.common.errors import DATA_SCHEMA_MISMATCH, DATA_SOURCE_MISSING, PipelineError
from pipeline.data.anonymize import Anonymizer
from pipeline.data.events import event_uids

SOURCE = "beth"
BETH_FILES: dict[str, str] = {
    "train": "labelled_training_data.csv",
    "val": "labelled_validation_data.csv",
    "test": "labelled_testing_data.csv",
}
BETH_COLUMNS: tuple[str, ...] = (
    "timestamp",
    "processId",
    "threadId",
    "parentProcessId",
    "userId",
    "mountNamespace",
    "processName",
    "hostName",
    "eventId",
    "eventName",
    "stackAddresses",
    "argsNum",
    "returnValue",
    "args",
    "sus",
    "evil",
)
HOST_MNT_NAMESPACE = 4026531840
SYSTEM_UID_LIMIT = 1000
LOW_PID_MAX = 2
DEFAULT_ANCHOR_UTC = "2021-01-01T00:00:00Z"

EVENT_NAME_CATEGORY: dict[str, str] = {
    **dict.fromkeys(
        (
            "execve",
            "execveat",
            "clone",
            "fork",
            "vfork",
            "kill",
            "tkill",
            "prctl",
            "ptrace",
            "sched_process_exit",
            "security_bprm_check",
            "setsid",
        ),
        "process",
    ),
    **dict.fromkeys(
        (
            "open",
            "openat",
            "close",
            "getdents64",
            "fstat",
            "stat",
            "lstat",
            "access",
            "faccessat",
            "security_file_open",
            "security_inode_unlink",
            "unlink",
            "unlinkat",
            "dup",
            "dup2",
            "dup3",
            "fchmodat",
            "chmod",
            "mmap",
            "mprotect",
            "symlink",
            "rename",
            "memfd_create",
        ),
        "file",
    ),
    **dict.fromkeys(
        (
            "socket",
            "connect",
            "accept",
            "accept4",
            "bind",
            "listen",
            "sendto",
            "recvfrom",
            "security_socket_connect",
            "security_socket_bind",
        ),
        "network",
    ),
    **dict.fromkeys(("cap_capable", "setuid", "setgid", "setreuid", "setregid", "setresuid", "setfsuid"), "auth"),
}

_PATH_RE = re.compile(r"'pathname', 'type': '[^']*', 'value': '([^']*)'")
_ADDR_RE = re.compile(r"'sin_port': '?(\d+)'?, 'sin_addr': '([\d.]+)'")


def event_category(event_name: pd.Series) -> pd.Series:
    return event_name.map(EVENT_NAME_CATEGORY).fillna("system")


def outcome_from_return(return_value: pd.Series) -> pd.Series:
    sign = np.sign(pd.to_numeric(return_value, errors="coerce"))
    return pd.Series(
        np.select([sign < 0, sign == 0, sign > 0], ["negative", "zero", "positive"], None),
        index=return_value.index,
        dtype=object,
    )


def target_from_args(args: pd.Series) -> pd.Series:
    text = args.fillna("").astype(str)
    path = text.str.extract(_PATH_RE)[0]
    addr = text.str.extract(_ADDR_RE)
    sock = (addr[1] + ":" + addr[0]).where(addr[1].notna())
    return path.where(path.notna(), sock).astype(object).where(lambda s: s.notna(), None)


def derived_flags(pid: pd.Series, ppid: pd.Series, uid: pd.Series, mnt: pd.Series) -> dict[str, pd.Series]:
    """Cờ dẫn xuất được phép (SRS 4.6) thay cho ID gốc (BR-03)."""
    return {
        "beth_pid_le2": pd.to_numeric(pid, errors="coerce").le(LOW_PID_MAX),
        "beth_ppid_le2": pd.to_numeric(ppid, errors="coerce").le(LOW_PID_MAX),
        "beth_uid_lt1000": pd.to_numeric(uid, errors="coerce").lt(SYSTEM_UID_LIMIT),
        "beth_mnt_host": pd.to_numeric(mnt, errors="coerce").eq(HOST_MNT_NAMESPACE),
    }


def label_class(sus: pd.Series, evil: pd.Series) -> pd.Series:
    return pd.Series(np.where(evil == 1, "evil", np.where(sus == 1, "sus", "benign")), index=evil.index, dtype=object)


def load_beth(raw_dir: Path, anonymizer: Anonymizer, anchor_utc: str = DEFAULT_ANCHOR_UTC) -> pd.DataFrame:
    frames = [_load_file(raw_dir / name, split, anonymizer, anchor_utc) for split, name in BETH_FILES.items()]
    return pd.concat(frames, ignore_index=True)


def _load_file(path: Path, split: str, anonymizer: Anonymizer, anchor_utc: str) -> pd.DataFrame:
    if not path.is_file():
        raise PipelineError(
            DATA_SOURCE_MISSING,
            f"không thấy tệp BETH {path}",
            "Tải BETH theo local-docs/DATA_GUIDE.md §2 vào data/raw/beth/.",
        )
    raw = pd.read_csv(path, low_memory=False)
    missing = [c for c in BETH_COLUMNS if c not in raw.columns]
    if missing:
        raise PipelineError(DATA_SCHEMA_MISMATCH, f"{path.name} thiếu cột {missing}")
    return map_beth(raw, path.name, split, anonymizer, anchor_utc)


def map_beth(
    raw: pd.DataFrame, source_file: str, split: str, anonymizer: Anonymizer, anchor_utc: str = DEFAULT_ANCHOR_UTC
) -> pd.DataFrame:
    anchor = pd.Timestamp(anchor_utc)
    row_id = pd.Series(np.arange(len(raw), dtype=np.int64), index=raw.index)
    parent = _parent_names(raw)
    evil = pd.to_numeric(raw["evil"], errors="coerce").fillna(0).astype(int)
    sus = pd.to_numeric(raw["sus"], errors="coerce").fillna(0).astype(int)
    out = pd.DataFrame(
        {
            "ts": anchor + pd.to_timedelta(pd.to_numeric(raw["timestamp"], errors="coerce"), unit="s"),
            "host_id": anonymizer.hosts(raw["hostName"].astype(object)),
            "os_family": "linux",
            "log_channel": "ebpf",
            "event_category": event_category(raw["eventName"]),
            "event_code": raw["eventName"].astype(object),
            "user": anonymizer.users(raw["userId"].astype(object).where(raw["userId"].notna(), None)),
            "process_name": raw["processName"].astype(object),
            "parent_process_name": parent,
            "command_line": raw["args"].astype(object),
            "target": target_from_args(raw["args"]),
            "outcome": outcome_from_return(raw["returnValue"]),
            "num_args": pd.to_numeric(raw["argsNum"], errors="coerce"),
            "raw_message": _raw_message(raw),
            "label": evil.astype("int8"),
            "label_class": label_class(sus, evil),
            "label_source": "original",
            "attack_technique": None,
            "attack_tactic": None,
            "source_dataset": SOURCE,
            "split": split,
            "scenario": "T2",
            "track": "L",
            "source_file": source_file,
            "row_id": row_id,
            **derived_flags(raw["processId"], raw["parentProcessId"], raw["userId"], raw["mountNamespace"]),
        },
        index=raw.index,
    )
    out["event_uid"] = event_uids(out["source_dataset"], out["source_file"], out["row_id"])
    return out


def _parent_names(raw: pd.DataFrame) -> pd.Series:
    """Tra tên tiến trình cha theo (hostName, parentProcessId) trong cùng tệp; không thấy → null."""
    first = raw.drop_duplicates(["hostName", "processId"])[["hostName", "processId", "processName"]]
    lookup = first.rename(columns={"processId": "parentProcessId", "processName": "_parent"})
    merged = raw[["hostName", "parentProcessId"]].merge(lookup, on=["hostName", "parentProcessId"], how="left")
    return pd.Series(merged["_parent"].to_numpy(), index=raw.index, dtype=object).where(lambda s: s.notna(), None)


def _raw_message(raw: pd.DataFrame) -> pd.Series:
    parts = ["eventName", "processName", "argsNum", "returnValue", "args"]
    text = raw[parts].astype(str)
    return text["eventName"].str.cat([text[c] for c in parts[1:]], sep=",")
