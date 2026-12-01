"""In bảng so sánh mô hình của một artifact và chỉ ra mô hình tốt nhất theo từng kịch bản.

    python tools/model_report.py artifacts/<run_id>            # bảng Markdown ra màn hình
    python tools/model_report.py artifacts/<run_id> --out report.md

Xếp hạng theo AUC-PR trung bình qua các seed (biến thể `full`), hòa thì xét F1. Đây là số liệu TEST để báo cáo;
việc chọn seed trực tuyến (`online_seed: auto`) và trọng số ensemble đã làm trên VALIDATION lúc huấn luyện.
Chỉ dùng thư viện chuẩn để chạy được cả ngoài .venv.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

TOO_GOOD_F1 = 0.99
TOO_GOOD_AUC = 0.999
SHOWN = ("auc_pr", "auc_roc", "f1", "precision", "recall", "fpr")


def _fmt(stat: dict | None) -> str:
    if not stat or stat.get("mean") is None:
        return "N/A"
    std = stat.get("std")
    return f"{stat['mean']:.3f}" + (f" ± {std:.3f}" if std else "")


def _rank_key(row: dict) -> tuple[float, float]:
    m = row.get("metrics") or {}
    return ((m.get("auc_pr") or {}).get("mean") or -1.0, (m.get("f1") or {}).get("mean") or -1.0)


def build_report(artifact: Path) -> str:
    manifest = json.loads((artifact / "manifest.json").read_text(encoding="utf-8"))
    metrics = json.loads((artifact / "metrics.json").read_text(encoding="utf-8"))
    rows = [r for r in metrics["aggregate"] if r.get("variant", "full") == "full"]
    lines = [
        f"# Báo cáo mô hình – {manifest['run_id']}",
        "",
        f"- Dữ liệu tổng hợp: {'CÓ' if manifest.get('synthetic') else 'không'}",
        f"- Seeds: {manifest.get('seeds')} – seed trực tuyến (mô hình được nạp vào dashboard): "
        f"**{manifest.get('online_seed')}**",
    ]
    for note in manifest.get("deviations", []):
        if "online_seed=auto" in note:
            lines.append(f"- {note}")
    lines.append("")
    best_lines = ["## Mô hình tốt nhất theo kịch bản (AUC-PR test trung bình)", ""]
    for scenario in sorted({r["scenario"] for r in rows}):
        group = sorted((r for r in rows if r["scenario"] == scenario), key=_rank_key, reverse=True)
        lines += [f"## Kịch bản {scenario}", "", "| Mô hình | n_seeds | " + " | ".join(SHOWN) + " | Ghi chú |"]
        lines.append("|" + "---|" * (len(SHOWN) + 3))
        for r in group:
            m = r.get("metrics") or {}
            note = r.get("reason") or ("" if r.get("status") == "OK" else r.get("status", ""))
            cells = " | ".join(_fmt(m.get(k)) for k in SHOWN)
            lines.append(f"| {r['model_id']} | {r.get('n_seeds', '')} | {cells} | {note or ''} |")
        lines.append("")
        ok = [r for r in group if r.get("status") == "OK" and _rank_key(r)[0] >= 0]
        if ok:
            top = ok[0]
            best_lines.append(f"- **{scenario}**: `{top['model_id']}` (AUC-PR {_fmt(top['metrics'].get('auc_pr'))})")
    suspicious = [f"{r['scenario']}/{r['model_id']}" for r in rows if _too_good(r)]
    if suspicious:
        best_lines += [
            "",
            f"> ⚠️ Kết quả \"quá đẹp\" (F1 ≥ {TOO_GOOD_F1} hoặc AUC-ROC ≥ {TOO_GOOD_AUC}) ở: {', '.join(suspicious)}.",
            "> Theo SRS phải kiểm rò rỉ trước khi báo cáo: `leakage_report.json`, biến thể `dedup`, chính sách chia",
            "> (`split_report.json`) – xem TEAM_SETUP_TRAINING_GUIDE §6.",
        ]
    return "\n".join(best_lines + [""] + lines)


def _too_good(row: dict) -> bool:
    m = row.get("metrics") or {}
    f1 = (m.get("f1") or {}).get("mean") or 0.0
    auc = (m.get("auc_roc") or {}).get("mean") or 0.0
    return f1 >= TOO_GOOD_F1 or auc >= TOO_GOOD_AUC


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("artifact_dir", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    report = build_report(args.artifact_dir)
    if args.out:
        args.out.write_text(report, encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
