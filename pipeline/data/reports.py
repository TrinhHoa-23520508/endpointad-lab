"""FR-DAT-011: bench_stats.json, split_report.json, datasheet.md – mọi số sinh tự động, thiếu → N/A."""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from pipeline.data.dedup import dup_rate
from pipeline.data.split import _iso
from pipeline.schema import SPLITS

NA = "N/A"


@dataclass(frozen=True)
class SourceInfo:
    source_dataset: str
    track: str
    scenario: str
    url: str
    license: str
    sha256: str | None = None
    files: tuple[str, ...] = ()
    rejected_rows: dict[str, int] = field(default_factory=dict)
    notes: tuple[str, ...] = ()


def _split_stats(frame: pd.DataFrame) -> dict[str, object]:
    if frame.empty:
        return {"n_events": 0, "n_pos": 0, "n_hosts": 0, "ts_min": None, "ts_max": None}
    return {
        "n_events": int(len(frame)),
        "n_pos": int(frame["label"].sum()),
        "n_hosts": int(frame["host_id"].nunique()),
        "ts_min": _iso(frame["ts"].min()),
        "ts_max": _iso(frame["ts"].max()),
    }


def source_stats(frame: pd.DataFrame, info: SourceInfo) -> dict[str, object]:
    part = frame[frame["source_dataset"] == info.source_dataset]
    return {
        "source_dataset": info.source_dataset,
        "track": info.track,
        "scenario": info.scenario,
        "splits": {s: _split_stats(part[part["split"] == s]) for s in SPLITS},
        "label_classes": _counts(part["label_class"]),
        "event_categories": _counts(part["event_category"]),
        "dup_in_train_rate_test": dup_rate(part),
        "rejected_rows": dict(info.rejected_rows),
        "sha256": info.sha256,
    }


def _counts(series: pd.Series) -> dict[str, int]:
    counts = series.fillna("null").astype(str).value_counts().sort_index()
    return {k: int(v) for k, v in counts.items()}


def bench_stats(
    tracks: dict[str, pd.DataFrame], injected: pd.DataFrame, sources: list[SourceInfo], synthetic: bool
) -> dict[str, object]:
    stats = [source_stats(tracks[info.track], info) for info in sources if info.track in tracks]
    techniques = sorted(injected["attack_technique"].dropna().unique().tolist()) if not injected.empty else []
    per_tech = _counts(injected["attack_technique"]) if not injected.empty else {}
    return {
        "synthetic": synthetic,
        "sources": stats,
        "injected": {
            "n_events": int(len(injected)),
            "techniques": techniques,
            "events_per_technique": per_tech,
            "dup_in_train_rate": dup_rate(injected),
        },
    }


def datasheet(
    stats: dict[str, object], split_report: dict[str, object], leakage: dict[str, object], sources: list[SourceInfo]
) -> str:
    lines = ["# Datasheet benchmark EndpointAD Lab", ""]
    if stats.get("synthetic"):
        lines += [
            "> **DỮ LIỆU DEMO TỔNG HỢP** – sinh bởi `python -m pipeline.data synth`; không phải dữ liệu thật.",
            "",
        ]
    lines += _sources_section(sources) + _counts_section(stats) + _split_section(split_report)
    lines += _leakage_section(leakage) + _attack_section(stats) + _limits_section(sources)
    return "\n".join(lines) + "\n"


def _sources_section(sources: list[SourceInfo]) -> list[str]:
    rows = [
        "## 1. Nguồn dữ liệu",
        "",
        "| Nguồn | Track | Kịch bản | URL | Giấy phép | SHA-256 |",
        "|---|---|---|---|---|---|",
    ]
    rows += [
        f"| {s.source_dataset} | {s.track} | {s.scenario} | {s.url} | {s.license} | `{s.sha256 or NA}` |"
        for s in sources
    ]
    return [*rows, ""]


def _counts_section(stats: dict[str, object]) -> list[str]:
    rows = [
        "## 2. Số sự kiện theo nguồn / split / nhãn",
        "",
        "| Nguồn | Track | Split | Sự kiện | Dương | Host | Từ | Đến |",
        "|---|---|---|---|---|---|---|---|",
    ]
    extra: list[str] = []
    for src in stats["sources"]:
        for split, s in src["splits"].items():
            rows.append(
                f"| {src['source_dataset']} | {src['track']} | {split} | {s['n_events']} | {s['n_pos']} | "
                f"{s['n_hosts']} | {s['ts_min'] or NA} | {s['ts_max'] or NA} |"
            )
        rate = src["dup_in_train_rate_test"]
        extra += [
            f"- **{src['source_dataset']}/{src['track']}** – lớp nhãn: {_fmt_counts(src['label_classes'])}; "
            f"event_category: {_fmt_counts(src['event_categories'])}; tỷ lệ test trùng train: "
            f"{NA if rate is None else f'{rate:.1%}'}; bản ghi bị loại: {_fmt_counts(src['rejected_rows'])}"
        ]
    return [*rows, "", *extra, ""]


def _fmt_counts(counts: dict[str, int]) -> str:
    return ", ".join(f"{k}={v}" for k, v in counts.items()) or "0"


def _split_section(split_report: dict[str, object]) -> list[str]:
    rows = ["## 3. Chính sách chia tập (FR-DAT-007)", ""]
    for scenario, rep in split_report.items():
        rows.append(
            f"- **{scenario}**: `{rep.get('method')}` (policy `{rep.get('policy', NA)}`)"
            f" – ranh giới: {rep.get('boundaries', NA)}"
        )
    return [*rows, ""]


def _leakage_section(leakage: dict[str, object]) -> list[str]:
    rows = [
        "## 4. Kiểm tra rò rỉ (FR-DAT-010)",
        "",
        f"Kết luận: **{leakage['verdict']}** (reviewed_by: {leakage.get('reviewed_by') or 'chưa duyệt'})",
        "",
        "| Kiểm tra | Kết quả | Chi tiết |",
        "|---|---|---|",
    ]
    rows += [f"| {c['id']} | {c['result']} | {c['detail']} |" for c in leakage["checks"]]
    return [*rows, ""]


def _attack_section(stats: dict[str, object]) -> list[str]:
    inj = stats["injected"]
    return [
        "## 5. Ánh xạ ATT&CK và T3",
        "",
        "- Nhãn gốc LMD-2023: EoRS → T1210, EoHT → T1550.002 (nguồn `lmd_label`, độ tin cậy MEDIUM).",
        f"- Technique cấy T3: {', '.join(inj['techniques']) or NA}; tổng {inj['n_events']} sự kiện; "
        f"theo technique: {_fmt_counts(inj['events_per_technique'])}.",
        "- Luật `configs/attack_rules.yaml`: bản nháp, độ tin cậy LOW, **chưa duyệt**.",
        "",
    ]


def _limits_section(sources: list[SourceInfo]) -> list[str]:
    notes = [f"- {s.source_dataset}: {n}" for s in sources for n in s.notes]
    return [
        "## 6. Giới hạn",
        "",
        "- Kết quả chỉ có giá trị trong phòng lab; không suy rộng sang môi trường doanh nghiệp.",
        "- `host_id`/`user` đã ẩn danh HMAC-SHA-256 (8 hex); không lưu bảng ánh xạ ngược.",
        *notes,
        "",
    ]
