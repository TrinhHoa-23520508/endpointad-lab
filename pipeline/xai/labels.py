"""Nhãn tiếng Việt cho tên đặc trưng (`feature_labels.vi.json`, FR-XAI-001)."""

from __future__ import annotations

from collections.abc import Iterable

STATIC_LABELS: dict[str, str] = {
    "hour_sin": "Giờ trong ngày (thành phần sin)",
    "hour_cos": "Giờ trong ngày (thành phần cos)",
    "num_args": "Số tham số dòng lệnh",
    "cmd_len": "Độ dài dòng lệnh",
    "cmd_entropy": "Độ hỗn loạn (entropy) của dòng lệnh",
    "cmd_special_chars": "Số ký tự đặc biệt trong dòng lệnh",
    "cmd_max_token_len": "Độ dài đoạn dài nhất trong dòng lệnh",
    "target_len": "Độ dài trường đích",
    "target_is_ip": "Đích là địa chỉ IP",
    "target_privileged_port": "Đích dùng cổng đặc quyền (< 1024)",
    "target_system_path": "Đích nằm trong thư mục hệ thống",
    "target_is_exe": "Đích là tệp thực thi/script",
    "outcome_fail": "Kết quả thất bại hoặc mã trả về âm",
    "proc_rarity": "Độ hiếm của tiến trình (so với train)",
    "parent_rarity": "Độ hiếm của tiến trình cha (so với train)",
    "pair_rarity": "Độ hiếm cặp tiến trình cha → con",
    "key_rarity": "Độ hiếm log key (mã sự kiện, tiến trình)",
    "beth_pid_le2": "PID thuộc {0, 1, 2}",
    "beth_ppid_le2": "PID cha thuộc {0, 1, 2}",
    "beth_uid_lt1000": "Tài khoản hệ thống (UID < 1000)",
    "beth_mnt_host": "Namespace mount của máy chủ",
}


def label_vi(feature: str) -> str:
    if feature in STATIC_LABELS:
        return STATIC_LABELS[feature]
    if feature.startswith("category="):
        return f"Nhóm sự kiện là '{feature.removeprefix('category=')}'"
    if feature.startswith("event_code="):
        return f"Mã sự kiện là {feature.removeprefix('event_code=')}"
    if feature.startswith("cmd_tfidf[") and feature.endswith("]"):
        return f"Dòng lệnh chứa cụm ký tự '{feature[len('cmd_tfidf[') : -1]}' (TF-IDF)"
    return feature


def build_labels(features: Iterable[str]) -> dict[str, str]:
    return {f: label_vi(f) for f in features}
