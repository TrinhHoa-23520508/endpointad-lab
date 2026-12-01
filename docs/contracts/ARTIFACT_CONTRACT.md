# Hợp đồng Artifact 1.0 (chi tiết hóa DR-03) – BẮT BUỘC cho pipeline, ml-service, api

Producer: `pipeline` (`python -m pipeline.models export`, hoặc `python -m pipeline.demo` cho artifact demo tổng hợp).
Consumer: `ml-service` (tải mô hình), `api` (nạp vào PostgreSQL bằng DuckDB JDBC đọc Parquet).
Kiểm: `python tools/validate_artifact.py artifacts/<run_id>` phải PASS.

Quy ước: Parquet nén zstd; JSON UTF-8; thời gian ISO 8601 UTC (`2026-11-20T09:14:03.120Z`) trong JSON; trong Parquet cột `ts` kiểu `timestamp[ms, tz=UTC]`. Tên trường snake_case. `track` ∈ `W` | `L`. `scenario` ∈ `T1` (W) | `T2` (L) | `T3` (W). Seed trực tuyến = 42.

## 1. Cây thư mục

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

`run_id` = `yyyyMMdd-HHmm-<gitShort>` (artifact demo: `yyyyMMdd-HHmm-demo000`). Tệp `[...]` tùy chọn: nếu mô hình chuỗi không huấn luyện được thì registry ghi `status: "N/A"` và không có tệp.

## 2. `manifest.json`

```json
{ "run_id": "20261129-1400-demo000", "contract_version": "1.0",
  "created_at": "2026-11-29T07:00:00Z", "git_commit": "demo000",
  "synthetic": true,
  "data_sha256": { "beth": "…", "lmd2023": "…", "evtx_attack": "…" },
  "seeds": [13, 42, 2026], "online_seed": 42,
  "libs": { "python": "3.11.9", "scikit-learn": "1.5.2", "xgboost": "2.1.1" },
  "features": { "W": ["…tên đặc trưng…"], "L": ["…"] },
  "policies": { "T1": "P1", "T2": "P2", "T3": "P1" },
  "deviations": [] }
```

`synthetic: true` bắt buộc khi dữ liệu là tổng hợp (dashboard hiện nhãn "DỮ LIỆU DEMO TỔNG HỢP").

## 3. `model_registry.json`

Mảng; mỗi phần tử một (track, model):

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

`family` ∈ classic | sequence | ensemble. `tau` là ngưỡng trên **điểm chuẩn hóa** [0,1] (seed 42). Trường `explainer: true` đánh dấu mô hình dùng cho SHAP (xgb ở W, iforest ở L).

## 4. Mô hình (`models/<track>/`)

- `feature_pipeline.joblib`: đối tượng có `transform(df: pandas.DataFrame) -> numpy.ndarray (float64)` và thuộc tính `feature_names_: list[str]`. Đầu vào là DataFrame cột `endpoint_event` (thiếu cột → coi như rỗng). Lớp tùy biến phải nằm trong package `pipeline` (ml-service cài `pipeline` như dependency).
- `<model>.joblib` (classic): đối tượng có `score(X: ndarray) -> ndarray` trả **điểm thô, lớn hơn = bất thường hơn** (iforest: `-score_samples`; pca: sai số tái tạo bình phương; rf/xgb: xác suất lớp 1). Thuộc tính `model_id`.
- `ecdf.json`: `{ "<model_id>": { "quantiles": [1001 số tăng dần] } }` — phân vị 0.000..1.000 của điểm thô trên validation. Chuẩn hóa: `norm(s) = searchsorted(quantiles, s, side="right") / 1001` rồi kẹp [0,1] (hàm tham chiếu: `pipeline.models.runtime.ecdf_normalize`).
- `ensemble.json`: `{ "weights": {model_id: w}, "tau": 0.95, "policy": "P1" }`. `ensemble = Σ w_i·norm_i / Σ w_i` trên mô hình khả dụng (thiếu → chuẩn hóa lại trọng số; mọi w=0 → đều).
- `feature_labels.vi.json`: `{ "<feature_name>": "Nhãn tiếng Việt" }`.
- `key_vocab.json`, `deeplog.pt`, `lstm_sup.pt`: tùy chọn (torch).

**Thư viện runtime dùng chung**: `pipeline/models/runtime.py` cung cấp

```python
class TrackScorer:
    @classmethod
    def load(cls, artifact_dir: Path, track: str) -> "TrackScorer": ...
    track: str; models: list[str]; tau_ens: float; weights: dict[str, float]
    def predict(self, events: list[dict]) -> list[dict]: ...  # xem ML_SERVICE_CONTRACT §2 phần tử predictions[]
```

ml-service CHỈ gọi `TrackScorer` (không tự cài lại ECDF/ensemble/SHAP) → điểm trực tuyến khớp `predictions/*.parquet` sai số < 1e-6 (FR-ING-003).

## 5. `events/<scenario>.parquet` (chỉ split test, DR-01)

| Cột | Kiểu | Ghi chú |
|---|---|---|
| event_uid | string (64 hex) | SHA-256 `source_dataset|source_file|row_or_record_id` |
| ts | timestamp[ms, UTC] | |
| host_id | string | `h_` + 8 hex |
| os_family | string | windows/linux |
| log_channel | string | sysmon/security/ebpf |
| event_category | string? | |
| event_code | string | |
| user | string? | `u_` + 8 hex |
| process_name, parent_process_name, command_line, target, outcome | string? | |
| num_args | int32? | |
| raw_message | string? | ≤ 2.000 ký tự |
| label | int8 | 0/1 |
| label_class | string? | |
| label_source | string | original / injected |
| attack_technique, attack_tactic | string? | |
| source_dataset | string | beth / lmd2023 / evtx_attack / synthetic |
| split | string | luôn `test` |
| scenario | string | T1/T2/T3 |
| track | string | W/L |

## 6. `predictions/<scenario>.parquet`

| Cột | Kiểu |
|---|---|
| event_uid | string |
| model_id | string (gồm `ensemble`) |
| seed | int32 (13/42/2026; mô hình không ngẫu nhiên vẫn ghi đủ 3 seed hoặc chỉ 42) |
| score_raw | float64 |
| score_norm | float64 [0,1] |
| is_anomaly | bool (score_norm ≥ tau của (track, model, seed)) |

API chỉ nạp `seed = 42`.

## 7. `shap_topk.parquet` (chỉ sự kiện có ensemble ≥ τens)

`event_uid, scenario, model_id, rank (1..5), feature, label_vi, value (float64), contribution (float64)`.

## 8. `attack_candidates.parquet`

`event_uid, scenario, rank (1..3), technique_id, name, tactic, confidence (HIGH/MEDIUM/LOW), source (injected/lmd_label/rule)`. Sự kiện không khớp: không có dòng (UI hiển thị UNKNOWN).

`attack_catalog.json`: `[{"technique_id":"T1003.001","name":"LSASS Memory","tactic":"Credential Access","url":"https://attack.mitre.org/techniques/T1003/001/"}]` — mọi technique xuất hiện ở bất kỳ tệp nào phải có trong catalog. Tactic theo tên ATT&CK Enterprise (Initial Access, Execution, Persistence, Privilege Escalation, Defense Evasion, Credential Access, Discovery, Lateral Movement, Collection, Command and Control, Exfiltration, Impact).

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

`variant` ∈ full | dedup. Mọi (scenario ∈ T1,T2,T3) × (model_id ∈ iforest,pca,rf,xgb,deeplog,lstm_sup,ensemble) × variant phải có một dòng `aggregate` (N/A nếu không chạy).

## 10. Đường cong

`curves/<scenario>_<model_id>_roc.csv`: `fpr,tpr,threshold` (≤ 1.001 dòng). `_pr.csv`: `recall,precision,threshold`. Seed 42, variant full.

`confusion_grid.csv`: `scenario,model_id,threshold,tp,fp,tn,fn` với threshold = 0.00, 0.01 … 1.00 (101 dòng mỗi cặp) trên điểm chuẩn hóa, seed 42, full.

## 11. `ablation.json`

`{ "rows": [ { "scenario": "T1", "config": "single:xgb" | "ensemble:uniform" | "ensemble:optimal" | "loo:-xgb", "auc_pr": 0.8, "f1": 0.7, "recall": 0.6 } ] }`.

## 12. `llm_explanations.jsonl`

Mỗi dòng: `{ "scenario": "T1", "event_uid": "<uid sự kiện điểm cao nhất của cụm>", "host_id": "…", "first_ts": "…", "rank": 1,
"llm_text": {"summary": "…", "reasons": ["…"], "suggested_actions": ["…"], "cited_features": ["…"]},
"faithfulness": 0.8, "prompt_version": "v1", "llm_model": "gemini-…|template", "tokens": 0, "latency_ms": 0 }`.
Không có khóa LLM → pipeline sinh bản `llm_model: "template"` (văn bản mẫu từ SHAP + technique, đánh dấu rõ). API khớp vào cảnh báo theo `event_uid` (cảnh báo chứa sự kiện đó).

## 13. Benchmark

- `bench_stats.json`: `{ "sources": [ { "source_dataset": "lmd2023", "track": "W", "scenario": "T1", "splits": { "train": {"n_events": 0, "n_pos": 0, "n_hosts": 0, "ts_min": "…", "ts_max": "…"}, "val": {…}, "test": {…} }, "label_classes": {"Normal": 0, "EoRS": 0} } ], "injected": { "n_events": 0, "techniques": ["T1003.001"] } }`
- `leakage_report.json`: `{ "checks": [ { "id": "split_disjoint", "result": "PASS|WARN|FAIL", "detail": "…" } ], "verdict": "PASS|WARN|FAIL", "reviewed_by": null }`
- `split_report.json`: `{ "T1": { "method": "time_60_20_20", "boundaries": {…} }, "T2": { "method": "original_by_host" } }`
- `datasheet.md`: Markdown (FE render có sanitize).

## 14. `attack_library.json` (FR-RPL-002)

```json
[ { "attack_scenario_id": "evtx_t1003_001_a", "technique_id": "T1003.001", "name": "LSASS Memory", "tactic": "Credential Access",
    "description_vi": "…", "events": [ { "offset_ms": 0, "os_family": "windows", "log_channel": "sysmon", "event_code": "10",
    "event_category": "process", "user": "u_…", "process_name": "rundll32.exe", "parent_process_name": "cmd.exe",
    "command_line": "…", "target": "lsass.exe", "num_args": 3, "raw_message": "…" } ] } ]
```

Chỉ track W. Không có host/ts (API thay bằng host người chọn + thời điểm mô phỏng + offset_ms).
