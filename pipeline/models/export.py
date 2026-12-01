"""FR-MDL-009: ghi cây artifact theo ARTIFACT_CONTRACT 1.0, đóng gói tar.gz + SHA-256."""

from __future__ import annotations

import csv
import hashlib
import json
import logging
import platform
import shutil
import subprocess
import tarfile
from collections.abc import Mapping
from dataclasses import asdict
from datetime import datetime
from importlib import metadata
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from pipeline.common.atomic import atomic_output_dir
from pipeline.common.errors import ARTIFACT_INCOMPLETE, PipelineError
from pipeline.models import evaluate as E
from pipeline.models.config import ExpConfig
from pipeline.models.metrics import METRIC_NAMES
from pipeline.models.runtime import ATTACK_RULES_FILE
from pipeline.models.train import TrackRun
from pipeline.schema import BETH_FLAG_COLUMNS, CONTRACT_VERSION, EVENT_COLUMNS, MODEL_IDS, SUPERVISED_MODELS
from pipeline.xai.attack import Rule
from pipeline.xai.labels import build_labels
from pipeline.xai.precompute import XaiOutputs, attack_frame, shap_frame

log = logging.getLogger(__name__)

BENCH_FILES = (
    "bench_stats.json",
    "leakage_report.json",
    "split_report.json",
    "datasheet.md",
    "attack_library.json",
    "attack_catalog.json",
)
LIBS = ("scikit-learn", "xgboost", "numpy", "pandas", "pyarrow", "torch", "shap", "joblib")
NO_GIT = "nogit00"
TS_TYPE = pa.timestamp("ms", tz="UTC")
EVENT_TYPES: dict[str, pa.DataType] = {
    "ts": TS_TYPE,
    "num_args": pa.int32(),
    "label": pa.int8(),
    "dup_in_train": pa.bool_(),
    **{flag: pa.bool_() for flag in BETH_FLAG_COLUMNS},
}


def git_short(cfg: ExpConfig) -> str:
    if cfg.git_commit != "auto":
        return cfg.git_commit
    try:
        result = subprocess.run(["git", "rev-parse", "--short=7", "HEAD"], capture_output=True, text=True, timeout=10)
    except OSError:
        return NO_GIT
    return result.stdout.strip() if result.returncode == 0 and result.stdout.strip() else NO_GIT


def make_run_id(now: datetime, commit: str) -> str:
    return f"{now:%Y%m%d-%H%M}-{commit}"


def write_parquet(frame: pd.DataFrame, path: Path, schema: pa.Schema | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    table = pa.Table.from_pandas(frame, schema=schema, preserve_index=False)
    pq.write_table(table, path, compression="zstd")


def write_json(data: Any, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1, default=_json_default), encoding="utf-8")


def _json_default(value: Any) -> Any:
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, Path):
        return value.as_posix()
    raise TypeError(f"không tuần tự hóa được {type(value)}")


def events_frame(frame: pd.DataFrame) -> tuple[pd.DataFrame, pa.Schema]:
    columns = [*EVENT_COLUMNS, *[c for c in BETH_FLAG_COLUMNS if c in frame.columns], "dup_in_train"]
    out = pd.DataFrame(index=frame.index)
    for col in columns:
        values = frame[col] if col in frame.columns else pd.Series([None] * len(frame), index=frame.index)
        out[col] = _typed(col, values)
    out["split"] = "test"
    schema = pa.schema([pa.field(c, EVENT_TYPES.get(c, pa.string())) for c in columns])
    return out.reset_index(drop=True), schema


def _typed(col: str, values: pd.Series) -> Any:
    if col == "ts":
        return pd.to_datetime(values, utc=True).astype("datetime64[ms, UTC]")
    if col == "num_args":
        return pd.array(pd.to_numeric(values, errors="coerce").round(), dtype="Int32")
    if col == "label":
        return values.fillna(0).astype("int8")
    if EVENT_TYPES.get(col) == pa.bool_():
        return values.fillna(False).astype(bool)
    return [None if v is None or v is pd.NA or (isinstance(v, float) and np.isnan(v)) else str(v) for v in values]


def build_artifact(
    work_root: Path,
    run_id: str,
    now: datetime,
    runs: Mapping[str, TrackRun],
    cfg: ExpConfig,
    xai: XaiOutputs,
    rules: list[Rule],
    deviations: list[str],
) -> Path:
    final = Path(work_root) / run_id
    with atomic_output_dir(final) as tmp:
        catalog = _bench(tmp, cfg, runs, xai)
        _models(tmp, runs, cfg, rules)
        _events_and_predictions(tmp, runs)
        _evaluation(tmp, run_id, runs, cfg, catalog)
        write_parquet(shap_frame(xai.shap_rows), tmp / "shap_topk.parquet")
        write_parquet(attack_frame(xai.attack_rows), tmp / "attack_candidates.parquet")
        with (tmp / "llm_explanations.jsonl").open("w", encoding="utf-8") as fh:
            for record in xai.explanations:
                fh.write(json.dumps(record, ensure_ascii=False) + "\n")
        write_json(_registry(runs, cfg, xai), tmp / "model_registry.json")
        write_json(_manifest(run_id, now, runs, cfg, xai, deviations), tmp / "manifest.json")
    return final


def _bench(tmp: Path, cfg: ExpConfig, runs: Mapping[str, TrackRun], xai: XaiOutputs) -> dict[str, dict[str, Any]]:
    bench_dir = cfg.data_dir / "bench"
    for name in BENCH_FILES:
        src = bench_dir / name
        if src.is_file():
            shutil.copyfile(src, tmp / name)
        else:
            log.warning("thiếu %s – sinh bản tối thiểu", src)
            _fallback_bench(name, tmp / name, runs)
    catalog = json.loads((tmp / "attack_catalog.json").read_text(encoding="utf-8"))
    by_id = {c["technique_id"]: c for c in catalog}
    for technique in sorted(_event_techniques(runs) | xai.techniques):
        if technique not in by_id:
            by_id[technique] = _catalog_stub(technique, runs)
    write_json(sorted(by_id.values(), key=lambda c: c["technique_id"]), tmp / "attack_catalog.json")
    return by_id


def _event_techniques(runs: Mapping[str, TrackRun]) -> set[str]:
    found: set[str] = set()
    for run in runs.values():
        for frame in run.data.scenarios.values():
            if "attack_technique" in frame.columns:
                found |= {t for t in frame["attack_technique"].dropna().unique() if t}
    return found


def _catalog_stub(technique: str, runs: Mapping[str, TrackRun]) -> dict[str, str]:
    try:
        from pipeline.data.attack import TECHNIQUES

        if technique in TECHNIQUES:
            return TECHNIQUES[technique].catalog_entry()
    except ImportError:
        pass
    tactic = ""
    for run in runs.values():
        for frame in run.data.scenarios.values():
            if "attack_tactic" in frame.columns:
                hit = frame.loc[frame["attack_technique"] == technique, "attack_tactic"].dropna()
                tactic = tactic or (str(hit.iloc[0]) if len(hit) else "")
    url = f"https://attack.mitre.org/techniques/{technique.replace('.', '/')}/"
    return {"technique_id": technique, "name": technique, "tactic": tactic, "url": url}


def _fallback_bench(name: str, path: Path, runs: Mapping[str, TrackRun]) -> None:
    if name == "datasheet.md":
        path.write_text("# Datasheet\n\nN/A – bench/datasheet.md không có trong dữ liệu đã xử lý.\n", encoding="utf-8")
        return
    payload: Any = {
        "bench_stats.json": {"sources": [], "injected": {"n_events": 0, "techniques": []}},
        "leakage_report.json": {"checks": [], "verdict": "WARN", "reviewed_by": None},
        "split_report.json": {},
        "attack_library.json": [],
        "attack_catalog.json": [],
    }[name]
    write_json(payload, path)


def _models(tmp: Path, runs: Mapping[str, TrackRun], cfg: ExpConfig, rules: list[Rule]) -> None:
    write_json({"rules": [_rule_json(r) for r in rules]}, tmp / "models" / ATTACK_RULES_FILE)
    for track, run in runs.items():
        model_dir = tmp / "models" / track
        model_dir.mkdir(parents=True, exist_ok=True)
        joblib.dump(run.pipeline, model_dir / "feature_pipeline.joblib")
        for model_id, model in run.online.classic.items():
            joblib.dump(model, model_dir / f"{model_id}.joblib")
        if run.online.sequence is not None:
            run.online.sequence.save(model_dir)
        seed_run = run.seeds[cfg.online_seed]
        ok = seed_run.ok_models()
        write_json({m: {"quantiles": seed_run.outcomes[m].quantiles.tolist()} for m in ok}, model_dir / "ecdf.json")
        write_json(
            {"weights": seed_run.weights, "tau": seed_run.ens_tau, "policy": run.policy}, model_dir / "ensemble.json"
        )
        write_json(build_labels(run.pipeline.feature_names_), model_dir / "feature_labels.vi.json")


def _rule_json(rule: Rule) -> dict[str, Any]:
    match: dict[str, Any] = {}
    for c in rule.conditions:
        if c.kind == "regex":
            match[f"{c.field}_regex"] = c.pattern.pattern
        elif c.kind == "contains":
            match[f"{c.field}_contains"] = list(c.values)
        else:
            match[c.field] = list(c.values)
    return {"id": rule.rule_id, "technique_id": rule.technique_id, "match": match}


def _events_and_predictions(tmp: Path, runs: Mapping[str, TrackRun]) -> None:
    for run in runs.values():
        for scenario, frame in run.data.scenarios.items():
            events, schema = events_frame(frame)
            write_parquet(events, tmp / "events" / f"{scenario}.parquet", schema)
            write_parquet(E.predictions_frame(run, scenario), tmp / "predictions" / f"{scenario}.parquet")


def _evaluation(tmp: Path, run_id: str, runs: Mapping[str, TrackRun], cfg: ExpConfig, catalog: Mapping) -> None:
    results, aggregates = E.evaluate_rows(runs)
    write_json(
        {
            "run_id": run_id,
            "metric_names": list(METRIC_NAMES),
            "results": results,
            "aggregate": aggregates,
            "per_technique": E.per_technique(runs, cfg.online_seed, catalog),
        },
        tmp / "metrics.json",
    )
    curves_dir = tmp / "curves"
    curves_dir.mkdir(exist_ok=True)
    for name, points in E.curve_tables(runs, cfg.online_seed).items():
        header = ("fpr", "tpr", "threshold") if name.endswith("_roc") else ("recall", "precision", "threshold")
        _write_csv(curves_dir / f"{name}.csv", header, points)
    _write_csv(
        tmp / "confusion_grid.csv",
        ("scenario", "model_id", "threshold", "tp", "fp", "tn", "fn"),
        E.confusion_rows(runs, cfg.online_seed),
    )
    write_json({"rows": E.ablation_rows(runs, cfg.online_seed, cfg.calibration.p2_quantile)}, tmp / "ablation.json")


def _write_csv(path: Path, header: tuple[str, ...], rows: Any) -> None:
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(header)
        writer.writerows(rows)


def _registry(runs: Mapping[str, TrackRun], cfg: ExpConfig, xai: XaiOutputs) -> list[dict[str, Any]]:
    entries = []
    for track, run in runs.items():
        seed_run = run.seeds[cfg.online_seed]
        for model_id in MODEL_IDS:
            if model_id == E.ENSEMBLE:
                entries.append(
                    {
                        "model_id": E.ENSEMBLE,
                        "track": track,
                        "family": "ensemble",
                        "supervised": False,
                        "tau": seed_run.ens_tau,
                        "policy": run.policy,
                        "status": "OK",
                        "reason": None,
                        "weights": seed_run.weights,
                        "files": [f"models/{track}/ensemble.json"],
                        "explainer": False,
                    }
                )
                continue
            o = seed_run.outcomes[model_id]
            entries.append(
                {
                    "model_id": model_id,
                    "track": track,
                    "family": o.family,
                    "supervised": model_id in SUPERVISED_MODELS,
                    "tau": o.tau if o.ok else None,
                    "policy": run.policy,
                    "status": o.status,
                    "reason": o.reason,
                    "files": _model_files(track, model_id) if o.ok else [],
                    "explainer": xai.explainers.get(track) == model_id,
                    "note": o.note,
                }
            )
    return entries


def _model_files(track: str, model_id: str) -> list[str]:
    if model_id in ("deeplog", "lstm_sup"):
        return [f"models/{track}/{model_id}.pt", f"models/{track}/key_vocab.json"]
    return [f"models/{track}/{model_id}.joblib"]


def _manifest(
    run_id: str, now: datetime, runs: Mapping[str, TrackRun], cfg: ExpConfig, xai: XaiOutputs, deviations: list[str]
) -> dict[str, Any]:
    policies = {}
    if "W" in runs:
        policies.update({"T1": runs["W"].policy, "T3": runs["W"].policy})
    if "L" in runs:
        policies["T2"] = runs["L"].policy
    return {
        "run_id": run_id,
        "contract_version": CONTRACT_VERSION,
        "created_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "git_commit": run_id.rsplit("-", 1)[-1],
        "synthetic": cfg.synthetic,
        "data_sha256": _data_sha(cfg),
        "seeds": list(cfg.seeds),
        "online_seed": cfg.online_seed,
        "libs": _libs(),
        "features": {t: r.pipeline.feature_names_ for t, r in runs.items()},
        "policies": policies,
        "deviations": deviations,
        "xai": {"explainers": xai.explainers, "additivity_max_error": xai.additivity},
        "config": _config_json(cfg),
    }


def _config_json(cfg: ExpConfig) -> dict[str, Any]:
    data = asdict(cfg)
    data["data_dir"] = cfg.data_dir.as_posix()
    data["work_dir"] = cfg.work_dir.as_posix()
    return data


def _data_sha(cfg: ExpConfig) -> dict[str, str]:
    path = cfg.data_dir / "bench" / "data_sha256.json"
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    return {p.stem: _sha256(p) for p in sorted(cfg.data_dir.glob("*.parquet"))}


def _libs() -> dict[str, str]:
    libs = {"python": platform.python_version()}
    for name in LIBS:
        try:
            libs[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            continue
    return libs


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def latest_run_dir(work_dir: Path, run_id: str | None = None) -> Path:
    if run_id:
        path = Path(work_dir) / run_id
        if not (path / "manifest.json").is_file():
            raise PipelineError(ARTIFACT_INCOMPLETE, f"{path} không có manifest.json")
        return path
    candidates = sorted(p for p in Path(work_dir).glob("*-*-*") if (p / "manifest.json").is_file())
    if not candidates:
        raise PipelineError(
            ARTIFACT_INCOMPLETE,
            f"không có run nào trong {work_dir}",
            "Chạy `python -m pipeline.models run --config ...` trước",
        )
    return candidates[-1]


def package(run_dir: Path, out_dir: Path) -> tuple[Path, str]:
    """Chép run vào `out_dir/<run_id>` (nguyên tử) + `<run_id>.tar.gz` + `<run_id>.tar.gz.sha256`."""
    out_dir = Path(out_dir)
    target = out_dir / run_dir.name
    if run_dir.resolve() != target.resolve():
        with atomic_output_dir(target) as tmp:
            shutil.copytree(run_dir, tmp, dirs_exist_ok=True)
    tar_path = out_dir / f"{run_dir.name}.tar.gz"
    with tarfile.open(tar_path, "w:gz") as tar:
        tar.add(target, arcname=run_dir.name)
    digest = _sha256(tar_path)
    tar_path.with_name(tar_path.name + ".sha256").write_text(f"{digest}  {tar_path.name}\n", encoding="utf-8")
    return target, digest
