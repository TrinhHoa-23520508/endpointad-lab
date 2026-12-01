"""FR-DAT-003: chuyển mẫu EVTX-ATTACK-SAMPLES (chỉ kênh Sysmon, Event ID có trong track W) → chuỗi tấn công mẫu.

Gắn technique theo `configs/evtx_technique_map.csv` (cột: sample_file, technique_id, include, status, reviewed_by).
Tệp lỗi/không đọc được → bỏ qua và ghi tên. Cần gói `python-evtx` (pipeline/requirements-data.txt).
"""

from __future__ import annotations

import logging
import re
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from pathlib import Path

import numpy as np
import pandas as pd

from pipeline.common.errors import CONFIG_INVALID, DATA_SOURCE_MISSING, PipelineError
from pipeline.data.anonymize import Anonymizer
from pipeline.data.attack import TECHNIQUES
from pipeline.data.events import event_uids
from pipeline.data.sysmon import map_sysmon

log = logging.getLogger(__name__)

SOURCE = "evtx_attack"
SYSMON_CHANNEL = "Microsoft-Windows-Sysmon/Operational"
MAP_COLUMNS = ("sample_file", "technique_id", "include")
_NS = {"e": "http://schemas.microsoft.com/win/2004/08/events/event"}


def load_technique_map(path: Path) -> pd.DataFrame:
    if not path.is_file():
        raise PipelineError(CONFIG_INVALID, f"không thấy bảng ánh xạ technique {path}")
    table = pd.read_csv(path, dtype=str, comment="#").fillna("")
    missing = [c for c in MAP_COLUMNS if c not in table.columns]
    if missing:
        raise PipelineError(CONFIG_INVALID, f"{path.name} thiếu cột {missing}")
    unknown = sorted(set(table["technique_id"]) - set(TECHNIQUES))
    if unknown:
        raise PipelineError(
            CONFIG_INVALID,
            f"{path.name}: technique không có trong catalog {unknown}",
            "Bổ sung vào pipeline/data/attack.py TECHNIQUES hoặc sửa bảng ánh xạ.",
        )
    return table[table["include"].str.lower().isin(["yes", "true", "1"])].reset_index(drop=True)


def parse_record_xml(xml: str) -> dict[str, object] | None:
    """Một bản ghi EVTX (XML) → dict cột kiểu Sysmon; kênh khác Sysmon → None."""
    root = ET.fromstring(xml)
    system = root.find("e:System", _NS)
    if system is None or system.findtext("e:Channel", default="", namespaces=_NS) != SYSMON_CHANNEL:
        return None
    created = system.find("e:TimeCreated", _NS)
    record: dict[str, object] = {
        "EventID": system.findtext("e:EventID", default="", namespaces=_NS),
        "UtcTime": created.get("SystemTime") if created is not None else None,
        "Computer": system.findtext("e:Computer", default="", namespaces=_NS),
        "EventRecordID": system.findtext("e:EventRecordID", default="", namespaces=_NS),
    }
    for data in root.iterfind("e:EventData/e:Data", _NS):
        name = data.get("Name")
        if name and name != "UtcTime":
            record[name] = data.text
    return record


def _iter_evtx(path: Path) -> Iterator[str]:
    try:
        from Evtx.Evtx import Evtx
    except ImportError as err:
        raise PipelineError(
            CONFIG_INVALID,
            "thiếu gói python-evtx",
            "Chạy: .venv/Scripts/python.exe -m pip install -r pipeline/requirements-data.txt",
        ) from err
    with Evtx(str(path)) as log_file:
        for rec in log_file.records():
            yield rec.xml()


def read_sample(path: Path) -> pd.DataFrame:
    rows = [r for r in (parse_record_xml(x) for x in _iter_evtx(path)) if r is not None]
    return pd.DataFrame.from_records(rows)


def sample_id_of(sample_file: str) -> str:
    stem = re.sub(r"[^a-z0-9]+", "_", Path(sample_file).stem.lower()).strip("_")
    return f"evtx_{stem}"


def map_sample(
    raw: pd.DataFrame, sample_file: str, technique_id: str, anonymizer: Anonymizer, allowed_event_ids: set[str]
) -> pd.DataFrame:
    mapped = map_sysmon(raw, SOURCE, sample_file, anonymizer)
    if "EventRecordID" in raw.columns:
        record_ids = pd.to_numeric(raw["EventRecordID"], errors="coerce")
        fallback = pd.Series(np.arange(len(raw)), index=raw.index)
        mapped["row_id"] = record_ids.fillna(fallback).astype("int64")
        mapped["event_uid"] = event_uids(mapped["source_dataset"], mapped["source_file"], mapped["row_id"])
    mapped = mapped[mapped["event_code"].isin(allowed_event_ids)]
    return mapped.assign(sample_id=sample_id_of(sample_file), attack_technique=technique_id)


def _read_or_skip(raw_dir: Path, sample_file: str, skipped: list[str]) -> pd.DataFrame | None:
    path = raw_dir / sample_file
    if not path.is_file():
        log.warning("Không thấy mẫu EVTX %s – bỏ qua", sample_file)
        skipped.append(sample_file)
        return None
    try:
        return read_sample(path)
    except PipelineError:
        raise
    except Exception as err:  # noqa: BLE001 – FR-DAT-003: tệp lỗi → bỏ qua, in tên
        log.warning("Bỏ qua mẫu EVTX lỗi %s: %s", sample_file, err)
        skipped.append(sample_file)
        return None


def load_evtx_samples(
    raw_dir: Path, technique_map: pd.DataFrame, anonymizer: Anonymizer, allowed_event_ids: set[str]
) -> tuple[pd.DataFrame, list[str]]:
    frames: list[pd.DataFrame] = []
    skipped: list[str] = []
    for row in technique_map.itertuples(index=False):
        raw = _read_or_skip(raw_dir, row.sample_file, skipped)
        if raw is None:
            continue
        sample = map_sample(raw, row.sample_file, row.technique_id, anonymizer, allowed_event_ids) if len(raw) else raw
        if sample.empty:
            log.warning("Mẫu %s không có sự kiện Sysmon hợp lệ – bỏ qua", row.sample_file)
            skipped.append(row.sample_file)
            continue
        frames.append(sample)
    if not frames:
        raise PipelineError(
            DATA_SOURCE_MISSING,
            f"không nạp được mẫu EVTX nào từ {raw_dir}",
            "Clone EVTX-ATTACK-SAMPLES theo DATA_GUIDE §4 và kiểm tra configs/evtx_technique_map.csv.",
        )
    return pd.concat(frames, ignore_index=True), skipped
