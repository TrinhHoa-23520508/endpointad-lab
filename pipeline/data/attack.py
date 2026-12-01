"""Danh mục ATT&CK dùng trong benchmark (attack_catalog.json) và thư viện tấn công (attack_library.json)."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

ATTACK_URL = "https://attack.mitre.org/techniques/{path}/"


@dataclass(frozen=True)
class Technique:
    technique_id: str
    name: str
    tactic: str
    description_vi: str

    def catalog_entry(self) -> dict[str, str]:
        return {
            "technique_id": self.technique_id,
            "name": self.name,
            "tactic": self.tactic,
            "url": ATTACK_URL.format(path=self.technique_id.replace(".", "/")),
        }


TECHNIQUES: dict[str, Technique] = {
    t.technique_id: t
    for t in (
        Technique(
            "T1210",
            "Exploitation of Remote Services",
            "Lateral Movement",
            "Khai thác dịch vụ từ xa để di chuyển ngang (nhãn EoRS của LMD-2023).",
        ),
        Technique(
            "T1550.002",
            "Pass the Hash",
            "Lateral Movement",
            "Dùng mã băm NTLM thay mật khẩu để xác thực tới máy khác (nhãn EoHT).",
        ),
        Technique(
            "T1550.003",
            "Pass the Ticket",
            "Lateral Movement",
            "Dùng vé Kerberos đánh cắp để xác thực tới máy khác (nhãn EoHT).",
        ),
        Technique(
            "T1003.001",
            "LSASS Memory",
            "Credential Access",
            "Đọc bộ nhớ tiến trình lsass.exe để trích xuất thông tin đăng nhập.",
        ),
        Technique(
            "T1059.001",
            "PowerShell",
            "Execution",
            "Chạy lệnh/mã PowerShell (thường mã hóa base64) để thực thi payload.",
        ),
        Technique(
            "T1547.001",
            "Registry Run Keys / Startup Folder",
            "Persistence",
            "Ghi khóa Run trong registry để tự khởi chạy khi đăng nhập.",
        ),
        Technique(
            "T1218.011", "Rundll32", "Defense Evasion", "Lạm dụng rundll32.exe để nạp DLL/mã độc né tránh phát hiện."
        ),
        Technique(
            "T1021.002",
            "SMB/Windows Admin Shares",
            "Lateral Movement",
            "Dùng chia sẻ quản trị ADMIN$/C$ qua SMB để sao chép và chạy công cụ.",
        ),
        Technique(
            "T1112", "Modify Registry", "Defense Evasion", "Sửa registry để tắt cơ chế bảo vệ hoặc che giấu cấu hình."
        ),
        Technique(
            "T1053.005", "Scheduled Task", "Execution", "Tạo tác vụ lập lịch (schtasks) để thực thi hoặc duy trì."
        ),
        Technique(
            "T1047",
            "Windows Management Instrumentation",
            "Execution",
            "Dùng WMI (wmic) để thực thi lệnh cục bộ hoặc từ xa.",
        ),
        Technique(
            "T1569.002", "Service Execution", "Execution", "Tạo/chạy dịch vụ Windows để thực thi lệnh (kiểu PsExec)."
        ),
        Technique("T1059.004", "Unix Shell", "Execution", "Chạy lệnh qua shell Unix (bash/sh)."),
        Technique(
            "T1105", "Ingress Tool Transfer", "Command and Control", "Tải công cụ từ máy chủ bên ngoài (wget/curl)."
        ),
        Technique(
            "T1222.002",
            "Linux and Mac File and Directory Permissions Modification",
            "Defense Evasion",
            "Đổi quyền tệp (chmod) để cho phép thực thi công cụ tải về.",
        ),
        Technique("T1496", "Resource Hijacking", "Impact", "Chiếm tài nguyên máy để đào tiền ảo."),
    )
}

LMD_LABEL_TECHNIQUE: dict[str, str] = {"EoRS": "T1210", "EoHT": "T1550.002"}


def technique(technique_id: str) -> Technique:
    return TECHNIQUES[technique_id]


def tactic_of(technique_id: str | None) -> str | None:
    if technique_id is None or technique_id not in TECHNIQUES:
        return None
    return TECHNIQUES[technique_id].tactic


def build_catalog(technique_ids: set[str]) -> list[dict[str, str]]:
    known = sorted(t for t in technique_ids if t in TECHNIQUES)
    return [TECHNIQUES[t].catalog_entry() for t in known]


LIBRARY_EVENT_FIELDS = (
    "os_family",
    "log_channel",
    "event_code",
    "event_category",
    "user",
    "process_name",
    "parent_process_name",
    "command_line",
    "target",
    "num_args",
    "raw_message",
)


def build_attack_library(samples: pd.DataFrame) -> list[dict[str, object]]:
    """ARTIFACT_CONTRACT §14: mỗi mẫu tấn công (sample_id) → chuỗi sự kiện với offset_ms, không host/ts."""
    library: list[dict[str, object]] = []
    for sample_id, group in samples.sort_values(["sample_id", "ts"], kind="mergesort").groupby("sample_id", sort=True):
        tech = technique(str(group["attack_technique"].iloc[0]))
        start = group["ts"].min()
        library.append(
            {
                "attack_scenario_id": str(sample_id),
                "technique_id": tech.technique_id,
                "name": tech.name,
                "tactic": tech.tactic,
                "description_vi": tech.description_vi,
                "events": [_library_event(row, start) for row in group.itertuples(index=False)],
            }
        )
    return library


def _library_event(row: object, start: pd.Timestamp) -> dict[str, object]:
    event: dict[str, object] = {"offset_ms": int((row.ts - start) / pd.Timedelta(milliseconds=1))}
    for field in LIBRARY_EVENT_FIELDS:
        value = getattr(row, field, None)
        event[field] = _jsonable(value)
    return event


def _jsonable(value: object) -> object:
    if value is None or (isinstance(value, float) and value != value) or value is pd.NA:
        return None
    if hasattr(value, "item"):
        return value.item()
    return value
