# Artifact contract 1.0 (refines DR-03) – MANDATORY for pipeline, ml-service, api

Producer: `pipeline` (`python -m pipeline.models export`, or `python -m pipeline.demo` for the synthetic demo artifact).
Consumers: `ml-service` (loads the models), `api` (imports into PostgreSQL, reading Parquet with DuckDB JDBC).
Check: `python tools/validate_artifact.py artifacts/<run_id>` must PASS.

Conventions: Parquet with zstd compression; JSON in UTF-8; times in JSON are ISO 8601 UTC (`2026-11-20T09:14:03.120Z`); in Parquet the `ts` column has type `timestamp[ms, tz=UTC]`. Field names in snake_case. `track` ∈ `W` | `L`. `scenario` ∈ `T1` (W) | `T2` (L) | `T3` (W). Online seed = 42 by default (or chosen automatically by validation with `online_seed: auto`; the value is recorded in `manifest.online_seed`).

## 1. Directory tree

```
artifacts/<run_id>/
  manifest.json
  model_registry.json
  models/W/ feature_pipeline.joblib  iforest.joblib pca.joblib rf.joblib xgb.joblib
             [deeplog.pt lstm_sup.pt key_vocab.json]  ecdf.json ensemble.json  feature_labels.vi.json
  models/L/ feature_pipeline.joblib  iforest.joblib pca.joblib [deeplog.pt key_vocab.json] ecdf.json ensemble.json feature_labels.vi.json
  events/T1.parquet events/T2.parquet events/T3.parquet
  predictions/T1.parquet predictions/T2.parquet predictions/T3.parquet
  shap_topk.parquet
  attack_candidates.parquet
  metrics.json
  curves/<scenario>_<model_id>_roc.csv  curves/<scenario>_<model_id>_pr.csv
  confusion_grid.csv
  ablation.json
  llm_explanations.jsonl
  bench_stats.json  leakage_report.json  split_report.json  datasheet.md
  attack_library.json
  attack_catalog.json
```

`run_id` = `yyyyMMdd-HHmm-<gitShort>` (demo artifact: `yyyyMMdd-HHmm-demo000`). Files in `[...]` are optional: if a sequence model could not be trained, the registry records `status: "N/A"` and the files are absent.

## 2. `manifest.json`

```json
{ "run_id": "20261129-1400-demo000", "contract_version": "1.0",
  "created_at": "2026-11-29T07:00:00Z", "git_commit": "demo000",
  "synthetic": true,
  "data_sha256": { "beth": "…", "lmd2023": "…", "evtx_attack": "…" },
  "seeds": [13, 42, 2026], "online_seed": 42,
  "libs": { "python": "3.11.9", "scikit-learn": "1.5.2", "xgboost": "2.1.1" },
  "features": { "W": ["…feature names…"], "L": ["…"] },
  "policies": { "T1": "P1", "T2": "P2", "T3": "P1" },
  "deviations": [] }
```

`synthetic: true` is mandatory when the data is synthetic (the dashboard shows a "SYNTHETIC DEMO DATA" banner).

## 3. `model_registry.json`

An array; one element per (track, model):

```json
[ { "model_id": "xgb", "track": "W", "family": "classic", "supervised": true,
    "tau": 0.973, "policy": "P1", "status": "OK", "reason": null,
    "files": ["models/W/xgb.joblib"], "explainer": true },
  { "model_id": "rf", "track": "L", "family": "classic", "supervised": true,
    "tau": null, "policy": "P2", "status": "N/A", "reason": "NO_POSITIVE_IN_TRAIN", "files": [] },
  { "model_id": "ensemble", "track": "W", "family": "ensemble", "supervised": false,
    "tau": 0.95, "policy": "P1", "status": "OK", "reason": null,
    "weights": { "iforest": 0.25, "pca": 0.0, "rf": 0.25, "xgb": 0.5 },
    "files": ["models/W/ensemble.json"] } ]
```

`family` ∈ classic | sequence | ensemble. `tau` is the threshold on the **normalized score** [0,1] (online seed). `explainer: true` marks the model used for SHAP (xgb for W, iforest for L).

## 4. Models (`models/<track>/`)

- `feature_pipeline.joblib`: object with `transform(df: pandas.DataFrame) -> numpy.ndarray (float32)` and the attribute `feature_names_: list[str]`. Input is a DataFrame of `endpoint_event` columns (missing column → treated as empty). Custom classes must live in the `pipeline` package (ml-service installs `pipeline` as a dependency).
- `<model>.joblib` (classic): object with `score(X: ndarray) -> ndarray` returning the **raw score, higher = more anomalous** (iforest: `-score_samples`; pca: squared reconstruction error; rf/xgb: probability of class 1). Attribute `model_id`.
- `ecdf.json`: `{ "<model_id>": { "quantiles": [1001 increasing numbers] } }` — quantiles 0.000..1.000 of raw scores on validation. Normalization: `norm(s) = searchsorted(quantiles, s, side="right") / 1001`, clipped to [0,1] (reference function: `pipeline.models.runtime.ecdf_normalize`).
- `ensemble.json`: `{ "weights": {model_id: w}, "tau": 0.95, "policy": "P1" }`. `ensemble = Σ w_i·norm_i / Σ w_i` over the available models (missing → weights renormalized; all w=0 → uniform).
- `feature_labels.vi.json`: `{ "<feature_name>": "Vietnamese label" }`.
- `key_vocab.json`, `deeplog.pt`, `lstm_sup.pt`: optional (torch).

**Shared runtime library**: `pipeline/models/runtime.py` provides

```python
class TrackScorer:
    @classmethod
    def load(cls, artifact_dir: Path, track: str) -> "TrackScorer": ...
    track: str; models: list[str]; tau_ens: float; weights: dict[str, float]
    def predict(self, events: list[dict]) -> list[dict]: ...  # see ML_SERVICE_CONTRACT §2, predictions[] element
```

ml-service ONLY calls `TrackScorer` (never re-implements ECDF/ensemble/SHAP) → online scores match `predictions/*.parquet` with error < 1e-6 (FR-ING-003).

## 5. `events/<scenario>.parquet` (test split only, DR-01)

| Column | Type | Notes |
|---|---|---|
| event_uid | string (64 hex) | SHA-256 of `source_dataset|source_file|row_or_record_id` |
| ts | timestamp[ms, UTC] | |
| host_id | string | `h_` + 8 hex |
| os_family | string | windows/linux |
| log_channel | string | sysmon/security/ebpf |
| event_category | string? | |
| event_code | string | |
| user | string? | `u_` + 8 hex |
| process_name, parent_process_name, command_line, target, outcome | string? | |
| num_args | int32? | |
| raw_message | string? | ≤ 2,000 characters |
| label | int8 | 0/1 |
| label_class | string? | |
| label_source | string | original / injected |
| attack_technique, attack_tactic | string? | |
| source_dataset | string | beth / lmd2023 / evtx_attack / synthetic |
| split | string | always `test` |
| scenario | string | T1/T2/T3 |
| track | string | W/L |

## 6. `predictions/<scenario>.parquet`

| Column | Type |
|---|---|
| event_uid | string |
| model_id | string (includes `ensemble`) |
| seed | int32 (13/42/2026; deterministic models still write all 3 seeds or only 42) |
| score_raw | float64 |
| score_norm | float64 [0,1] |
| is_anomaly | bool (score_norm ≥ tau of (track, model, seed)) |

The API imports only the online seed (`manifest.online_seed`, 42 by default).

## 7. `shap_topk.parquet` (only events with ensemble ≥ τens)

`event_uid, scenario, model_id, rank (1..5), feature, label_vi, value (float64), contribution (float64)`.

## 8. `attack_candidates.parquet`

`event_uid, scenario, rank (1..3), technique_id, name, tactic, confidence (HIGH/MEDIUM/LOW), source (injected/lmd_label/rule)`. Events without a match have no row (the UI shows UNKNOWN).

`attack_catalog.json`: `[{"technique_id":"T1003.001","name":"LSASS Memory","tactic":"Credential Access","url":"https://attack.mitre.org/techniques/T1003/001/"}]` — every technique that appears in any file must be in the catalog. Tactics use ATT&CK Enterprise names (Initial Access, Execution, Persistence, Privilege Escalation, Defense Evasion, Credential Access, Discovery, Lateral Movement, Collection, Command and Control, Exfiltration, Impact).

## 9. `metrics.json`

```json
{ "run_id": "…", "metric_names": ["precision","recall","f1","fpr","specificity","auc_roc","auc_pr","precision_at_100","train_seconds","infer_ms_per_1000"],
  "results": [ { "scenario": "T1", "variant": "full", "model_id": "xgb", "seed": 42,
                 "policy": "P1", "tau": 0.97,
                 "metrics": { "f1": 0.81, "precision": null }, "status": { "precision": "N/A:ZERO_DENOMINATOR" } } ],
  "aggregate": [ { "scenario": "T1", "variant": "full", "model_id": "xgb", "n_seeds": 3, "policy": "P1",
                   "status": "OK", "reason": null,
                   "metrics": { "f1": { "mean": 0.81, "std": 0.01 }, "precision": { "mean": null, "std": null, "reason": "ZERO_DENOMINATOR" } } },
                 { "scenario": "T2", "variant": "full", "model_id": "rf", "n_seeds": 0, "policy": "P2",
                   "status": "N/A", "reason": "NO_POSITIVE_IN_TRAIN", "metrics": {} } ],
  "per_technique": [ { "scenario": "T3", "model_id": "ensemble", "technique_id": "T1003.001", "tactic": "Credential Access",
                       "n_events": 12, "n_detected": 9, "recall": 0.75 } ] }
```

`variant` ∈ full | dedup. Every (scenario ∈ T1,T2,T3) × (model_id ∈ iforest,pca,rf,xgb,deeplog,lstm_sup,ensemble) × variant must have one `aggregate` row (N/A if not run).

## 10. Curves

`curves/<scenario>_<model_id>_roc.csv`: `fpr,tpr,threshold` (≤ 1,001 rows). `_pr.csv`: `recall,precision,threshold`. Online seed, variant full.

`confusion_grid.csv`: `scenario,model_id,threshold,tp,fp,tn,fn` with threshold = 0.00, 0.01 … 1.00 (101 rows per pair) on the normalized score, online seed, full.

## 11. `ablation.json`

`{ "rows": [ { "scenario": "T1", "config": "single:xgb" | "ensemble:uniform" | "ensemble:optimal" | "loo:-xgb", "auc_pr": 0.8, "f1": 0.7, "recall": 0.6 } ] }`.

## 12. `llm_explanations.jsonl`

One line each: `{ "scenario": "T1", "event_uid": "<uid of the highest-scoring event of the cluster>", "host_id": "…", "first_ts": "…", "rank": 1,
"llm_text": {"summary": "…", "reasons": ["…"], "suggested_actions": ["…"], "cited_features": ["…"]},
"faithfulness": 0.8, "prompt_version": "v1", "llm_model": "gemini-…|template", "tokens": 0, "latency_ms": 0 }`.
No LLM key → the pipeline generates `llm_model: "template"` records (template text from SHAP + technique, clearly marked). The API attaches them to alerts by `event_uid` (the alert containing that event).

## 13. Benchmark

- `bench_stats.json`: `{ "sources": [ { "source_dataset": "lmd2023", "track": "W", "scenario": "T1", "splits": { "train": {"n_events": 0, "n_pos": 0, "n_hosts": 0, "ts_min": "…", "ts_max": "…"}, "val": {…}, "test": {…} }, "label_classes": {"Normal": 0, "EoRS": 0} } ], "injected": { "n_events": 0, "techniques": ["T1003.001"] } }`
- `leakage_report.json`: `{ "checks": [ { "id": "split_disjoint", "result": "PASS|WARN|FAIL", "detail": "…" } ], "verdict": "PASS|WARN|FAIL", "reviewed_by": null }`
- `split_report.json`: `{ "T1": { "method": "time_60_20_20" | "time_blocks_10_6_2_2" | "interleaved_blocks_<n>_6_2_2", "boundaries": {…}, "deviation"?: "…" }, "T2": { "method": "original_by_host" } }`
- `datasheet.md`: Markdown (the FE renders it sanitized).

## 14. `attack_library.json` (FR-RPL-002)

```json
[ { "attack_scenario_id": "evtx_t1003_001_a", "technique_id": "T1003.001", "name": "LSASS Memory", "tactic": "Credential Access",
    "description_vi": "…", "events": [ { "offset_ms": 0, "os_family": "windows", "log_channel": "sysmon", "event_code": "10",
    "event_category": "process", "user": "u_…", "process_name": "rundll32.exe", "parent_process_name": "cmd.exe",
    "command_line": "…", "target": "lsass.exe", "num_args": 3, "raw_message": "…" } ] } ]
```

Track W only. No host/ts (the API substitutes the host chosen by the user + simulated time + offset_ms).
