"""FR-DAT-004: ánh xạ bản ghi Sysmon (CSV/EVTX đã phẳng hóa) → `endpoint_event` theo DR-01 và Bảng 77.

Chấp nhận biến thể tên cột (hoa/thường, dấu cách, gạch dưới, tiền tố kiểu `EventData.`/`System.`).
"""

from __future__ import annotations

import json
import re

import numpy as np
import pandas as pd

from pipeline.common.errors import DATA_SCHEMA_MISMATCH, PipelineError
from pipeline.data.anonymize import Anonymizer
from pipeline.data.events import event_uids
from pipeline.schema import SYSMON_EVENT_CATEGORY

CANONICAL_ALIASES: dict[str, tuple[str, ...]] = {
    "EventID": ("eventid", "eventcode", "id"),
    "UtcTime": ("utctime", "systemtime", "timecreated", "timecreatedsystemtime", "timestamp", "time", "datetime"),
    "Computer": ("computer", "computername", "hostname", "host"),
    "User": ("user", "username", "targetuser"),
    "Image": ("image", "processname", "process"),
    "SourceImage": ("sourceimage",),
    "ParentImage": ("parentimage",),
    "CommandLine": ("commandline", "cmdline"),
    "TargetFilename": ("targetfilename",),
    "DestinationIp": ("destinationip", "dstip"),
    "DestinationPort": ("destinationport", "dstport"),
    "TargetImage": ("targetimage",),
    "TargetObject": ("targetobject",),
    "QueryName": ("queryname",),
    "PipeName": ("pipename",),
    "ImageLoaded": ("imageloaded",),
}
REQUIRED_SYSMON: tuple[str, ...] = ("EventID", "UtcTime", "Computer")
TARGET_FIELD_BY_CODE: dict[str, str] = {
    "2": "TargetFilename",
    "7": "ImageLoaded",
    "10": "TargetImage",
    "11": "TargetFilename",
    "12": "TargetObject",
    "13": "TargetObject",
    "14": "TargetObject",
    "15": "TargetFilename",
    "17": "PipeName",
    "18": "PipeName",
    "22": "QueryName",
    "23": "TargetFilename",
    "26": "TargetFilename",
}
RAW_FIELDS: tuple[str, ...] = ("event_code", "process_name", "parent_process_name", "command_line", "target")


def _norm(name: str) -> str:
    last = re.split(r"[./]", str(name))[-1]
    return re.sub(r"[^a-z0-9]", "", last.lower())


_DATE_PATTERN = r"\d{4}-\d{1,2}-\d{1,2}|\d{1,2}/\d{1,2}/\d{4}"
_TIME_SAMPLE = 2000


def is_sysmon_column(name: str) -> bool:
    """Cột nguồn có được ánh xạ dùng không (để chỉ đọc các cột cần thiết từ CSV lớn)."""
    lookup = {alias for canon, aliases in CANONICAL_ALIASES.items() for alias in (_norm(canon), *aliases)}
    return _norm(name) in lookup


def canonicalize_columns(raw: pd.DataFrame) -> pd.DataFrame:
    """Đổi tên cột biến thể về tên Sysmon chuẩn; cột không nhận ra giữ nguyên.

    Nhiều cột cùng ánh xạ về một tên chuẩn → cột trùng đúng tên chuẩn thắng; riêng thời gian chọn cột có
    nhiều giá trị ngày-giờ đầy đủ nhất (LMD-2023 thật có `UtcTime` dạng "mm:ss.f" và `SystemTime` đầy đủ).
    Cột thua mà trùng tên chuẩn bị đổi thành `<tên>__alt` để không sinh cột trùng tên.
    """
    lookup = {alias: canon for canon, aliases in CANONICAL_ALIASES.items() for alias in (_norm(canon), *aliases)}
    candidates: dict[str, list[str]] = {}
    for col in raw.columns:
        canon = lookup.get(_norm(col))
        if canon:
            candidates.setdefault(canon, []).append(col)
    renamed: dict[str, str] = {}
    for canon, cols in candidates.items():
        if canon == "UtcTime" and len(cols) > 1:
            chosen = max(cols, key=lambda c: _full_datetime_share(raw[c]))
        else:
            chosen = canon if canon in cols else cols[0]
        for col in cols:
            if col == chosen:
                renamed[col] = canon
            elif col == canon:
                renamed[col] = f"{canon}__alt"
    return raw.rename(columns=renamed)


def _full_datetime_share(values: pd.Series) -> float:
    sample = values.dropna().astype(str).head(_TIME_SAMPLE)
    if sample.empty:
        return 0.0
    return float(sample.str.contains(_DATE_PATTERN, regex=True).mean())


def blank_placeholders(raw: pd.DataFrame, placeholders: frozenset[str]) -> pd.DataFrame:
    """Giá trị giữ chỗ (vd. "0" trong LMD-2023 thật cho trường không thuộc loại sự kiện) → thiếu (None).

    Chỉ áp cho trường nội dung Sysmon (Image, CommandLine, User, đích…), không cho EventID/thời gian/Computer.
    """
    lookup = {alias: canon for canon, aliases in CANONICAL_ALIASES.items() for alias in (_norm(canon), *aliases)}
    out = raw.copy()
    for col in raw.columns:
        canon = lookup.get(_norm(col))
        if canon and canon not in REQUIRED_SYSMON:
            values = out[col]
            out[col] = values.where(~values.astype(str).str.strip().isin(placeholders), None)
    return out


def require_columns(df: pd.DataFrame, source_file: str) -> None:
    missing = [c for c in REQUIRED_SYSMON if c not in df.columns]
    if missing:
        raise PipelineError(
            DATA_SCHEMA_MISMATCH,
            f"{source_file}: thiếu cột Sysmon {missing}",
            f"Cột hiện có: {list(df.columns)[:30]} … – xem DATA_GUIDE §8 về biến thể tên cột.",
        )


def basename(path: pd.Series) -> pd.Series:
    text = path.astype(object).where(path.notna(), None)
    return text.map(lambda p: None if p is None or str(p) in ("", "-") else re.split(r"[\\/]", str(p))[-1])


def count_tokens(cmd: pd.Series) -> pd.Series:
    return cmd.map(lambda c: None if c is None or c != c else len(str(c).split()))


def _col(df: pd.DataFrame, name: str) -> pd.Series:
    if name in df.columns:
        return df[name].astype(object).where(df[name].notna(), None)
    return pd.Series([None] * len(df), index=df.index, dtype=object)


def _target(df: pd.DataFrame, code: pd.Series) -> pd.Series:
    target = pd.Series([None] * len(df), index=df.index, dtype=object)
    for event_code, field in TARGET_FIELD_BY_CODE.items():
        mask = code == event_code
        if mask.any():
            target[mask] = _col(df, field)[mask]
    net = code == "3"
    if net.any():
        ip, port = _col(df, "DestinationIp"), _col(df, "DestinationPort")
        target[net] = (ip.astype(str) + ":" + port.map(_port_text))[net].where(ip[net].notna(), None)
    return target


def _port_text(port: object) -> str:
    try:
        return str(int(float(port)))
    except (TypeError, ValueError):
        return str(port)


def parse_event_code(values: pd.Series) -> pd.Series:
    numeric = pd.to_numeric(values, errors="coerce")
    text = numeric.map(lambda v: None if v != v else str(int(v)))
    return text.astype(object).where(text.notna(), None)


def map_sysmon(raw: pd.DataFrame, source_dataset: str, source_file: str, anonymizer: Anonymizer) -> pd.DataFrame:
    """Không gán nhãn/split/scenario – bên gọi bổ sung theo nguồn."""
    df = canonicalize_columns(raw)
    require_columns(df, source_file)
    code = parse_event_code(df["EventID"])
    command_line = _col(df, "CommandLine")
    image = _col(df, "Image").where(_col(df, "Image").notna(), _col(df, "SourceImage"))
    out = pd.DataFrame(
        {
            "ts": pd.to_datetime(df["UtcTime"], utc=True, errors="coerce", format="mixed"),
            "host_id": anonymizer.hosts(_col(df, "Computer")),
            "os_family": "windows",
            "log_channel": "sysmon",
            "event_category": code.map(SYSMON_EVENT_CATEGORY),
            "event_code": code,
            "user": anonymizer.users(_col(df, "User")),
            "process_name": basename(image),
            "parent_process_name": basename(_col(df, "ParentImage")),
            "command_line": command_line,
            "target": _target(df, code),
            "outcome": None,
            "num_args": count_tokens(command_line),
            "source_dataset": source_dataset,
            "source_file": source_file,
            "row_id": np.arange(len(df), dtype=np.int64),
        },
        index=df.index,
    )
    out["raw_message"] = compact_raw_message(out)
    out["event_uid"] = event_uids(out["source_dataset"], out["source_file"], out["row_id"])
    return out


def compact_raw_message(df: pd.DataFrame) -> pd.Series:
    """Bản gốc rút gọn không chứa host/user/ID tiến trình (BR-02, BR-03)."""
    records = df[list(RAW_FIELDS)].astype(object).where(df[list(RAW_FIELDS)].notna(), None).to_dict("records")
    return pd.Series([json.dumps(r, ensure_ascii=False) for r in records], index=df.index, dtype=object)
