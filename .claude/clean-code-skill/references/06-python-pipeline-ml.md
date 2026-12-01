# 06. Python: pipeline, ML Service and tools

Applies to `pipeline/`, `ml-service/`, `tools/`, `scripts/`. Python 3.12 (SRS says 3.11 – see PRODUCT_STATUS §9 #4); dependencies pinned in `requirements*.txt` and recorded in `manifest.json` (NFR-REP-001).

## General rules

- Full type hints; `@dataclass(frozen=True)` or Pydantic for config; YAML validated against `configs/schema/*.json`, invalid → `CONFIG_INVALID`.
- Explicit randomness: `rng = np.random.default_rng(seed)`, `torch.manual_seed(seed)`, `random_state=seed` for scikit-learn/XGBoost. Seed ∈ {13, 42, 2026}; online scoring uses the models of the online seed (42, or chosen by validation with `online_seed: auto`).
- Tabular I/O: zstd-compressed Parquet; UTF-8 JSON/CSV for small files. Times in UTC milliseconds.
- Each CLI step: read inputs → check existence/checksum/schema → compute with pure functions → write to a temporary folder → rename atomically. A failure midway never overwrites the old result.
- Errors carry SRS codes (`DATA_SOURCE_MISSING`, `DATA_SCHEMA_MISMATCH`, `CONFIG_INVALID`, `SPLIT_INFEASIBLE`, `INJECTION_TECHNIQUE_SEEN`, `FEATURE_FORBIDDEN`, `ARTIFACT_INCOMPLETE`); the CLI prints how to fix it and exits with a non-zero code.
- A model that is not applicable → `status="N/A"` + reason, the other models continue. Exceeding 30 minutes/seed (sequence models) → `TIMEOUT`, use the best checkpoint if any.
- Structured logs; never print secrets or full LLM prompts.
- Tests never read `data/raw`; use synthetic fixtures.

## CLI

```
python -m pipeline.data build --config configs/bench.yaml      # real data
python -m pipeline.data synth --out data/processed --seed 42    # synthetic data
python -m pipeline.models run --config configs/exp.yaml
python -m pipeline.models export --config configs/exp.yaml --out artifacts/
python -m pipeline.demo --out artifacts                         # synthetic demo artifact end to end
python scripts/fetch_datasets.py                                # download the 3 real datasets
python scripts/import_artifact.py <run_id>.tar.gz               # validate + import + activate
python tools/model_report.py artifacts/<run_id>                 # comparison table, best model per scenario
make reproduce        # rebuild everything from raw data with the recorded seeds
```

## Quick algorithm reference (values fixed in the SRS)

| Step | Specification |
|---|---|
| FR-DAT-001 BETH | Read the 3 files `labelled_{training,validation,testing}_data.csv`; keep the original split by host; `label=evil`, `label_sus=sus` |
| FR-DAT-002 LMD-2023 | Normal→0, EoRS/EoHT→1; keep `label_class`; match the published counts ±1% (Normal 1,611,637; EoRS 110,746; EoHT 30,507) or explain in the datasheet. The real release uses numeric labels 0/1/2. ATLASv2: same output contract |
| FR-DAT-003 EVTX | Sysmon channel only, Event IDs present in LMD-2023 (Table 77); technique from the reviewed `configs/evtx_technique_map.csv`; broken files → skipped + name logged |
| FR-DAT-004 normalize | Map to `endpoint_event` (section 4.6); ts UTC ms; `event_uid` = SHA-256(`source_dataset|source_file|row_or_record_id`); missing `ts`,`host_id`,`os_family`,`log_channel`,`event_code` → dropped, counted in `rejected_rows` by reason (≤ 0.5% per source or explained) |
| FR-DAT-005 anonymization | HMAC-SHA-256 with `ANON_KEY`, truncated to 8 hex, prefix `h_`/`u_`; no reverse mapping stored |
| FR-DAT-006 window | Sort by (host_id, ts, event_uid); window 50, step 25 within each host and split; label 1 if ≥ 1 event has label 1; < 50 → 1 padded window `<PAD>`, `is_short=true` |
| FR-DAT-007 split | BETH `host_original`; LMD `chronological` 60/20/20; a split with < 1% of positives → `time_blocks` (10 consecutive blocks, 6/2/2); optional 3rd fallback `interleaved_blocks` (deviation, MAN-REV-006); infeasible → `SPLIT_INFEASIBLE`; write `split_report.json` |
| FR-DAT-008 dedup | Event key = SHA-1 of normalized feature fields (without ts and identifiers); window key = SHA-1 of the `keys[]` sequence; `dup_in_train` flag; metrics computed for both `full` and `dedup` |
| FR-DAT-009 inject T3 | Default 3 times/technique; shift the first event to a random (seeded) time within the test period, keep relative spacing; replace host/user with ones present in test; `label=1`, `label_source=injected`; technique present in train/val → `INJECTION_TECHNIQUE_SEEN` |
| FR-DAT-010 leakage | Injected-vs-benign classifier on non-content features (null pattern of 20 fields, string lengths, Δt to the previous event on the same host, hour of day), 5-fold CV; AUC ≤ 0.75 PASS, ≤ 0.90 WARN, > 0.90 FAIL (mitigate and rerun; still FAIL → `leakage_flag=true`) |
| FR-DAT-011 datasheet | `datasheet.md`, `bench_stats.json`; every number generated automatically; missing → "N/A" |
| FR-MDL-001 features | Fit on train only: (a) tabular features; (b) TF-IDF character 3–5-grams of `command_line`, 500 dimensions; (c) rarity of parent→child pairs and `process_name` (log train frequency); (d) log key = (`event_code`, `process_name` if in the train top-200, otherwise `OTHER`); saved as `feature_pipeline.joblib`; float32 |
| FR-MDL-002 classic | iforest (n_estimators=200, max_samples=256, contamination='auto'); pca (95% variance, score = squared reconstruction error, StandardScaler); rf (300, balanced_subsample, min_samples_leaf=2); xgb (400, max_depth=6, lr=0.1, subsample=0.8, scale_pos_weight=neg/pos, tree_method='hist'). RF/XGB on T2 → N/A `NO_POSITIVE_IN_TRAIN` (unless TBD-06 decides to use `sus`) |
| FR-MDL-003 sequence | DeepLog: embedding 32, LSTM 2×64, h=10, g=9, batch 1,024, Adam 1e-3, ≤ 10 epochs, only label-0 train windows. lstm_sup: embedding 32, BiLSTM 64 + attention, window 50, BCE pos_weight, batch 256, Adam 1e-3, ≤ 10 epochs, early stopping after 3 epochs on val AUC-PR. T2 lstm_sup → N/A |
| FR-MDL-004 calibrate | ECDF on validation scores (1,001 quantiles) → `score_norm` ∈ [0,1]; P1 (val ≥ 30 positives): τ maximizing F1; P2: τ = 99th percentile (target FPR 1%); T3 uses T1's τ |
| FR-MDL-005 ensemble | Weighted average of the normalized scores of available models; P1: grid w ∈ {0, .25, .5, .75, 1}, normalized to sum 1, maximizing val AUC-PR; P2: uniform weights; N/A models dropped and weights renormalized |
| FR-MDL-006 evaluate | Precision, Recall, F1, FPR, Specificity, AUC-ROC, AUC-PR, Precision@100, train time, inference time per 1,000 samples (median of 5 runs); T3 adds per-technique Recall; ROC/PR curves + confusion matrices at 101 thresholds 0.00–1.00 |
| FR-MDL-007 seeds | mean ± std, actual `n_seeds`, key `aggregate`; online seed fixed or chosen by validation |
| FR-MDL-008 ablation | Each model, uniform ensemble, optimal ensemble, leave-one-out on T1 and T3 → `ablation.json` |
| FR-MDL-009 export | `artifacts/<run_id>/` (run_id `yyyyMMdd-HHmm-<gitShort>`, contract 1.0) + `<run_id>.tar.gz` + SHA-256 |
| FR-XAI-001 SHAP | TreeSHAP XGBoost (T1, T3), Isolation Forest (T2); top-5 {feature, label_vi, value, contribution} for events above τens; Vietnamese labels from `feature_labels.vi.json` |
| FR-XAI-002 ATT&CK | ≤ 3 candidates: injected HIGH → original LMD label MEDIUM (EoRS→T1210; EoHT→T1550.002, T1550.003) → `attack_rules.yaml` LOW → UNKNOWN; techniques not in the catalog are dropped |
| FR-XAI-003 LLM | Precompute top-50 per scenario; prompt with `prompt_version`; input ≤ 4,000 tokens, only anonymized fields + top-5 SHAP + technique + scores, no true labels; temperature 0.2; JSON output `{summary (≤ 120 words), reasons[], suggested_actions[], cited_features[]}`; 20-second timeout; ≤ 1 retry; invalid schema → `LLM_OUTPUT_INVALID`, not stored; cache by `(alert_id, prompt_version, llm_model)` |
| FR-XAI-004 faithfulness | \|cited ∩ top-5 SHAP\| / \|cited\|; empty citations → 0; < 0.6 → "explanation may not be faithful" label |

## Artifact contract (DR-03) – mandatory files

See `docs/contracts/ARTIFACT_CONTRACT.md`: `manifest.json` · `model_registry.json` · `models/<track>/` (feature_pipeline.joblib, iforest.joblib, pca.joblib, rf.joblib, xgb.joblib, deeplog.pt, lstm_sup.pt, key_vocab.json, ecdf.json, ensemble.json) · `events/<scenario>.parquet` · `predictions/<scenario>.parquet` · `metrics.json` · `curves/<scenario>_<model>_{roc,pr}.csv` · `confusion_grid.csv` · `ablation.json` · `shap_topk.parquet` · `attack_candidates.parquet` · `llm_explanations.jsonl` · `bench_stats.json` · `leakage_report.json` · `split_report.json` · `datasheet.md` · `attack_library.json` · `attack_catalog.json`.

## ML Service (FastAPI)

- Starts with only the artifact folder (`ARTIFACT_DIR=/artifacts`, read-only); no DB access; no port published to the host; called only by the business API.
- `POST /predict {track, events[]}` → `predictions[]: {event_uid, scores{model: norm}, ensemble, is_anomaly, shap_top5, attack_candidates}`; uses exactly the feature pipeline, ECDF, weights and τ of the active artifact. Track without models → `MODEL_NOT_AVAILABLE` 422.
- Sequence models: buffer of the 50 latest keys per `host_id`; DeepLog scores once h=10 is available, lstm_sup once 50 are available; not enough → that model does not join the event's ensemble, weights renormalized.
- `POST /explain` → `{llm_text, faithfulness, tokens, latency_ms}`; `GET /models` → loaded registry, artifact version, state; `POST /reload`; `GET /health`.
- Performance: batch of 50 events p95 ≤ 200 ms (tabular models + ensemble). Models are loaded once at start/reload, never per request.
- LLM: respect `Retry-After` on 429; quota exhausted → stop sending new requests, return `LLM_QUOTA_EXCEEDED`; keys only from env.
- JSON logs with the `traceId` received from the API header (NFR-OBS-001).

## Checklist before reporting done (Python)

- [ ] `ruff check` and `ruff format --check` clean; full type hints.
- [ ] Explicit seeds; reruns give the same hash/result.
- [ ] calibrate/ensemble never read test; no forbidden fields in features.
- [ ] Errors use the right SRS codes; old results never overwritten.
- [ ] N/A instead of 0 when not computable.
- [ ] Every run parameter recorded in `manifest.json`.
