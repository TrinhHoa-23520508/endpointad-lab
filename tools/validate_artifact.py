"""Kiểm artifact theo ARTIFACT_CONTRACT 1.0: `python tools/validate_artifact.py artifacts/<run_id> [--load]`.

In PASS/FAIL từng mục; thoát 0 nếu PASS hết, 1 nếu có FAIL (ARTIFACT_INCOMPLETE).
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

CONTRACT_VERSION = "1.0"
RUN_ID = re.compile(r"^\d{8}-\d{4}-[0-9A-Za-z]+$")
SCENARIO_TRACK = {"T1": "W", "T2": "L", "T3": "W"}
MODEL_IDS = ("iforest", "pca", "rf", "xgb", "deeplog", "lstm_sup", "ensemble")
TOP_FILES = (
    "manifest.json",
    "model_registry.json",
    "shap_topk.parquet",
    "attack_candidates.parquet",
    "metrics.json",
    "confusion_grid.csv",
    "ablation.json",
    "llm_explanations.jsonl",
    "bench_stats.json",
    "leakage_report.json",
    "split_report.json",
    "datasheet.md",
    "attack_library.json",
    "attack_catalog.json",
)
MANIFEST_KEYS = (
    "run_id",
    "contract_version",
    "created_at",
    "git_commit",
    "synthetic",
    "data_sha256",
    "seeds",
    "online_seed",
    "libs",
    "features",
    "policies",
    "deviations",
)
REGISTRY_KEYS = ("model_id", "track", "family", "supervised", "tau", "policy", "status", "reason", "files")
EVENT_COLUMNS = (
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
PRED_COLUMNS = {
    "event_uid": "string",
    "model_id": "string",
    "seed": "int32",
    "score_raw": "double",
    "score_norm": "double",
    "is_anomaly": "bool",
}
SHAP_COLUMNS = ("event_uid", "scenario", "model_id", "rank", "feature", "label_vi", "value", "contribution")
ATTACK_COLUMNS = ("event_uid", "scenario", "rank", "technique_id", "name", "tactic", "confidence", "source")
LLM_KEYS = (
    "scenario",
    "event_uid",
    "host_id",
    "first_ts",
    "rank",
    "llm_text",
    "faithfulness",
    "prompt_version",
    "llm_model",
    "tokens",
    "latency_ms",
)
N_QUANTILES = 1001
GRID_ROWS = 101
TAU_TOLERANCE = 1e-9


class Report:
    def __init__(self) -> None:
        self.failures: list[str] = []
        self.passes = 0

    def check(self, name: str, fn: Callable[[], None]) -> None:
        try:
            fn()
        except Exception as exc:  # mỗi mục độc lập: ghi FAIL và tiếp tục
            self.failures.append(name)
            print(f"FAIL {name}: {exc}")
            return
        self.passes += 1
        print(f"PASS {name}")


def _require(cond: bool, message: str) -> None:
    if not cond:
        raise AssertionError(message)


def _json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


class Validator:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.manifest: dict[str, Any] = {}
        self.registry: list[dict[str, Any]] = []
        self.catalog: set[str] = set()

    @property
    def tracks(self) -> list[str]:
        return sorted({e["track"] for e in self.registry})

    @property
    def scenarios(self) -> list[str]:
        return [s for s, t in SCENARIO_TRACK.items() if t in self.tracks]

    def run(self, report: Report, load: bool) -> None:
        report.check("files", self.files)
        report.check("manifest", self.check_manifest)
        report.check("model_registry", self.check_registry)
        report.check("attack_catalog", self.check_catalog)
        report.check("models", self.check_models)
        report.check("events", self.check_events)
        report.check("predictions", self.check_predictions)
        report.check("shap_topk", self.check_shap)
        report.check("attack_candidates", self.check_attack)
        report.check("metrics", self.check_metrics)
        report.check("curves", self.check_curves)
        report.check("confusion_grid", self.check_grid)
        report.check("ablation", self.check_ablation)
        report.check("llm_explanations", self.check_llm)
        report.check("bench", self.check_bench)
        if load:
            report.check("runtime_load", self.check_runtime)

    def files(self) -> None:
        missing = [f for f in TOP_FILES if not (self.root / f).is_file()]
        _require(not missing, f"thiếu {missing}")

    def check_manifest(self) -> None:
        self.manifest = _json(self.root / "manifest.json")
        missing = [k for k in MANIFEST_KEYS if k not in self.manifest]
        _require(not missing, f"thiếu khóa {missing}")
        _require(self.manifest["contract_version"] == CONTRACT_VERSION, "contract_version phải là 1.0")
        _require(bool(RUN_ID.match(self.manifest["run_id"])), "run_id sai dạng yyyyMMdd-HHmm-<git>")
        _require(self.manifest["run_id"] == self.root.name, "run_id khác tên thư mục")
        _require(isinstance(self.manifest["synthetic"], bool), "synthetic phải là bool")
        _require(self.manifest["online_seed"] in self.manifest["seeds"], "online_seed không thuộc seeds")

    def check_registry(self) -> None:
        self.registry = _json(self.root / "model_registry.json")
        _require(isinstance(self.registry, list) and self.registry, "registry rỗng")
        for e in self.registry:
            missing = [k for k in REGISTRY_KEYS if k not in e]
            _require(not missing, f"{e.get('model_id')}: thiếu {missing}")
            _require(e["track"] in ("W", "L"), f"track sai {e['track']}")
            _require(e["family"] in ("classic", "sequence", "ensemble"), f"family sai {e['family']}")
            _require(e["status"] in ("OK", "N/A"), f"status sai {e['status']}")
            if e["status"] == "OK":
                _require(
                    e["tau"] is not None and 0.0 <= e["tau"] <= 1.0, f"{e['track']}/{e['model_id']} tau ngoài [0,1]"
                )
                lost = [f for f in e["files"] if not (self.root / f).is_file()]
                _require(not lost, f"{e['track']}/{e['model_id']} thiếu tệp {lost}")
            else:
                _require(bool(e["reason"]), f"{e['track']}/{e['model_id']} N/A thiếu reason")
        for track in self.tracks:
            ens = [e for e in self.registry if e["track"] == track and e["model_id"] == "ensemble"]
            _require(len(ens) == 1 and "weights" in ens[0], f"track {track} thiếu ensemble có weights")

    def check_catalog(self) -> None:
        catalog = _json(self.root / "attack_catalog.json")
        for c in catalog:
            _require(c.get("url", "").startswith("https://attack.mitre.org/"), f"{c.get('technique_id')} thiếu url")
            _require(bool(c.get("name")) and "tactic" in c, f"{c.get('technique_id')} thiếu name/tactic")
        self.catalog = {c["technique_id"] for c in catalog}

    def check_models(self) -> None:
        for track in self.tracks:
            d = self.root / "models" / track
            for name in ("feature_pipeline.joblib", "ecdf.json", "ensemble.json", "feature_labels.vi.json"):
                _require((d / name).is_file(), f"thiếu models/{track}/{name}")
            ecdf = _json(d / "ecdf.json")
            ok = [
                e["model_id"]
                for e in self.registry
                if e["track"] == track and e["status"] == "OK" and e["family"] != "ensemble"
            ]
            for model_id in ok:
                q = np.asarray(ecdf[model_id]["quantiles"], dtype=float)
                _require(len(q) == N_QUANTILES, f"{track}/{model_id}: cần 1001 phân vị")
                _require(bool(np.all(np.diff(q) >= 0)), f"{track}/{model_id}: phân vị không tăng")
            ens = _json(d / "ensemble.json")
            _require({"weights", "tau", "policy"} <= set(ens), f"{track}: ensemble.json thiếu khóa")
            _require(set(ens["weights"]) <= set(ok), f"{track}: trọng số cho mô hình không khả dụng")

    def check_events(self) -> None:
        for scenario in self.scenarios:
            table = pq.read_table(self.root / "events" / f"{scenario}.parquet")
            missing = [c for c in EVENT_COLUMNS if c not in table.column_names]
            _require(not missing, f"{scenario}: thiếu cột {missing}")
            _require(str(table.schema.field("ts").type) == "timestamp[ms, tz=UTC]", f"{scenario}: ts sai kiểu")
            _require(str(table.schema.field("label").type) == "int8", f"{scenario}: label phải int8")
            frame = table.select(["event_uid", "split", "scenario", "track"]).to_pandas()
            _require(frame["event_uid"].is_unique, f"{scenario}: event_uid trùng")
            _require(bool((frame["split"] == "test").all()), f"{scenario}: split phải là test")
            _require(bool((frame["scenario"] == scenario).all()), f"{scenario}: cột scenario sai")
            _require(bool((frame["track"] == SCENARIO_TRACK[scenario]).all()), f"{scenario}: cột track sai")

    def check_predictions(self) -> None:
        taus = {(e["track"], e["model_id"]): e["tau"] for e in self.registry if e["status"] == "OK"}
        online = self.manifest.get("online_seed", 42)
        for scenario in self.scenarios:
            table = pq.read_table(self.root / "predictions" / f"{scenario}.parquet")
            for col, typ in PRED_COLUMNS.items():
                _require(col in table.column_names, f"{scenario}: thiếu {col}")
                _require(str(table.schema.field(col).type) in (typ, "large_string"), f"{scenario}: {col} sai kiểu")
            pred = table.to_pandas()
            _require(bool(pred["score_norm"].between(0.0, 1.0).all()), f"{scenario}: score_norm ngoài [0,1]")
            seed42 = pred[pred["seed"] == online]
            _require(not seed42.empty, f"{scenario}: không có seed {online}")
            events = set(
                pq.read_table(self.root / "events" / f"{scenario}.parquet", columns=["event_uid"]).column(0).to_pylist()
            )
            _require(set(seed42["event_uid"]) <= events, f"{scenario}: event_uid không có trong events")
            ens = seed42[seed42["model_id"] == "ensemble"]
            _require(set(ens["event_uid"]) == events, f"{scenario}: thiếu điểm ensemble cho một số sự kiện")
            for model_id, part in seed42.groupby("model_id"):
                tau = taus.get((SCENARIO_TRACK[scenario], model_id))
                _require(tau is not None, f"{scenario}: dự đoán của mô hình không OK {model_id}")
                # Trong dải ±TAU_TOLERANCE quanh τ, sai số làm tròn số thực có thể cho cả hai kết quả.
                clear = (part["score_norm"] - tau).abs() > TAU_TOLERANCE
                expected = part["score_norm"] >= tau
                ok = (expected == part["is_anomaly"]) | ~clear
                _require(bool(ok.all()), f"{scenario}/{model_id}: is_anomaly ≠ norm ≥ τ")

    def check_shap(self) -> None:
        frame = pq.read_table(self.root / "shap_topk.parquet").to_pandas()
        missing = [c for c in SHAP_COLUMNS if c not in frame.columns]
        _require(not missing, f"thiếu cột {missing}")
        if not frame.empty:
            _require(bool(frame["rank"].between(1, 5).all()), "rank ngoài 1..5")
            _require(int(frame.groupby(["scenario", "event_uid"]).size().max()) <= 5, "> 5 dòng mỗi sự kiện")

    def check_attack(self) -> None:
        frame = pq.read_table(self.root / "attack_candidates.parquet").to_pandas()
        missing = [c for c in ATTACK_COLUMNS if c not in frame.columns]
        _require(not missing, f"thiếu cột {missing}")
        _require(bool(frame["confidence"].isin(["HIGH", "MEDIUM", "LOW"]).all()), "confidence sai")
        _require(bool(frame["source"].isin(["injected", "lmd_label", "rule"]).all()), "source sai")
        _require(bool(frame["rank"].between(1, 3).all()), "rank ngoài 1..3")
        outside = set(frame["technique_id"]) - self.catalog
        _require(not outside, f"technique ngoài catalog: {sorted(outside)}")

    def check_metrics(self) -> None:
        metrics = _json(self.root / "metrics.json")
        _require({"run_id", "metric_names", "results", "aggregate", "per_technique"} <= set(metrics), "thiếu khóa")
        keys = {(a["scenario"], a["variant"], a["model_id"]) for a in metrics["aggregate"]}
        need = {(s, v, m) for s in SCENARIO_TRACK for v in ("full", "dedup") for m in MODEL_IDS}
        _require(not (need - keys), f"thiếu aggregate {sorted(need - keys)[:5]}")
        for a in metrics["aggregate"]:
            _require(a["status"] in ("OK", "N/A"), "status aggregate sai")
            _require(a["status"] == "OK" or bool(a["reason"]), f"{a['scenario']}/{a['model_id']} N/A thiếu reason")
        outside = {p["technique_id"] for p in metrics["per_technique"]} - self.catalog
        _require(not outside, f"per_technique ngoài catalog: {sorted(outside)}")

    def check_curves(self) -> None:
        files = sorted((self.root / "curves").glob("*.csv"))
        _require(bool(files), "không có đường cong")
        for path in files:
            with path.open(encoding="utf-8") as fh:
                rows = list(csv.reader(fh))
            header = ["fpr", "tpr", "threshold"] if path.stem.endswith("_roc") else ["recall", "precision", "threshold"]
            _require(rows[0] == header, f"{path.name}: header sai")
            _require(len(rows) - 1 <= N_QUANTILES, f"{path.name}: > 1001 dòng")

    def check_grid(self) -> None:
        with (self.root / "confusion_grid.csv").open(encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        _require(bool(rows), "rỗng")
        counts: dict[tuple[str, str], int] = {}
        for r in rows:
            counts[(r["scenario"], r["model_id"])] = counts.get((r["scenario"], r["model_id"]), 0) + 1
        bad = {k: v for k, v in counts.items() if v != GRID_ROWS}
        _require(not bad, f"cần 101 ngưỡng mỗi cặp: {bad}")

    def check_ablation(self) -> None:
        rows = _json(self.root / "ablation.json")["rows"]
        for r in rows:
            _require({"scenario", "config", "auc_pr", "f1", "recall"} <= set(r), "thiếu khóa")

    def check_llm(self) -> None:
        with (self.root / "llm_explanations.jsonl").open(encoding="utf-8") as fh:
            for i, line in enumerate(fh, start=1):
                rec = json.loads(line)
                missing = [k for k in LLM_KEYS if k not in rec]
                _require(not missing, f"dòng {i}: thiếu {missing}")
                text = rec["llm_text"]
                _require(
                    {"summary", "reasons", "suggested_actions", "cited_features"} <= set(text), f"dòng {i}: llm_text"
                )
                _require(0.0 <= rec["faithfulness"] <= 1.0, f"dòng {i}: faithfulness ngoài [0,1]")

    def check_bench(self) -> None:
        _require(isinstance(_json(self.root / "attack_library.json"), list), "attack_library phải là mảng")
        leakage = _json(self.root / "leakage_report.json")
        _require(leakage.get("verdict") in ("PASS", "WARN", "FAIL"), "leakage verdict sai")
        _require("sources" in _json(self.root / "bench_stats.json"), "bench_stats thiếu sources")

    def check_runtime(self) -> None:
        from pipeline.models.runtime import TrackScorer

        for track in self.tracks:
            scorer = TrackScorer.load(self.root, track)
            _require(bool(scorer.models), f"{track}: không nạp được mô hình")


def _utf8_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def main(argv: list[str] | None = None) -> int:
    _utf8_console()
    parser = argparse.ArgumentParser(description="Kiểm artifact theo ARTIFACT_CONTRACT 1.0")
    parser.add_argument("artifact_dir", type=Path)
    parser.add_argument("--load", action="store_true", help="thử nạp TrackScorer cho mỗi track")
    args = parser.parse_args(argv)
    report = Report()
    if not (args.artifact_dir / "manifest.json").is_file():
        print(f"FAIL ARTIFACT_INCOMPLETE: {args.artifact_dir} không có manifest.json")
        return 1
    Validator(args.artifact_dir).run(report, args.load)
    if report.failures:
        print(f"RESULT: FAIL (ARTIFACT_INCOMPLETE) – {len(report.failures)} mục lỗi: {report.failures}")
        return 1
    print(f"RESULT: PASS ({report.passes} mục)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
