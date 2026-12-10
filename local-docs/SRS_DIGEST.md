# SRS Digest – EndpointAD Lab

Structured summary of **SRS v1.0** (`SRS_EndpointAD_Lab.pdf`, baseline 24/11/2026; **v1.1 of 11/12/2026** aligns the SRS with the implemented code – its changes are listed in the SRS version-history table 2 and in `PRODUCT_STATUS.md` §9; where this digest and v1.1 differ, v1.1 wins) and **Planning v1.0** (`Planning_EndpointAD_Lab (1).pdf`). Purpose: let a later AI session grasp all requirements without rereading 160+ PDF pages. (The source PDFs are in Vietnamese; this digest is an English translation.)

> When in doubt, or when exact wording is needed: **the PDF wins**. PDF page numbers are given as `(SRS p. N)` to open the right place. If the digest is found to differ from the PDF, fix the digest immediately.

---

## 1. Product and goals

EndpointAD Lab is a web application running locally with Docker Compose that detects anomalies in endpoint logs (SRS p. 1–2):

1. **Offline machine-learning pipeline (Python)**: combines public datasets into a normalized benchmark *EndpointAD-Bench*, trains/evaluates several off-the-shelf models, produces explanations and MITRE ATT&CK mappings, exports a versioned artifact.
2. **Online scoring service (FastAPI)** + **business API (Spring Boot)**: receive events, score them, create alerts, push in real time.
3. **Dashboard (React)** with 11 pages: monitoring, investigation, model comparison, demo.

| Goal | Content |
|---|---|
| G-01 | A usable demo covering the full flow "log in → detection → explanation → alert" |
| G-02 | Traceable, reproducible research results (combined benchmark, 6 models + ensemble, strict protocol) |
| G-03 | Honest and safe: no train/test leakage, no redistribution of license-restricted data, no leaked API keys |

The team does **not** collect/generate raw logs itself (BR-01). The team's contribution: the data combination, the evaluation protocol, the ensemble, the explanation layer, the visualization system.

Research questions: **RQ1** which model is best under correct evaluation; **RQ2** does a heterogeneous ensemble beat individual models; **RQ3** can unseen techniques be detected; **RQ4** are explanations faithful.

Traceable needs (CN): CN.01.1 ranked/filterable alert list; CN.01.2 overview by time/host/severity; CN.02.1 behaviour-based detection; CN.02.2 measuring unseen techniques; CN.03.1 common schema normalization; CN.03.2 datasheet + reproduction scripts; CN.04.1 strict evaluation protocol; CN.04.2 fair comparison with baselines; CN.05.1 feature explanations; CN.05.2 controlled natural-language explanations; CN.06.1 ATT&CK mapping; CN.06.2 coverage visualization; CN.07.1 stable real-time "log shooting" with fallback; CN.07.2 one-command deployment, numbers matching the experiments.

## 2. Scope

| In scope | Out of scope (H.4) |
|---|---|
| Combine BETH (Linux) + LMD-2023 (Windows Sysmon) into `endpoint_event`; inject EVTX-ATTACK-SAMPLES into test | Own log collection, attack testbeds, logs from real machines as evaluation data |
| 6 models (iforest, pca, rf, xgb, deeplog, lstm_sup) + ensemble | Training/fine-tuning LLMs, LogBERT/NeuralLog, provenance graphs (Kairos, MAGIC, Flash, DARPA TC/OpTC) |
| SHAP, ATT&CK mapping, top-k LLM explanations | An LLM as the main detector; automatic response/blocking |
| Scoring via API, real-time test replay, 11-page dashboard | Agents installed on user machines, production SIEM/EDR, multi-tenancy, network–host correlation |
| 3 roles ADMIN/ANALYST/VIEWER, pre-created accounts | Self-registration, email verification, SSO, mobile apps |

Priority order on conflicts: decisions approved in the SRS → the requester's requirements → technical design → un-updated discussions. Instructor feedback enters via Appendix I.3, never implicitly.

## 3. Technology, environment, constraints (SRS 2.4–2.7)

- API: **Java 21, Spring Boot 3.x** (Web, Security, Data JPA, WebSocket/STOMP, Flyway). ML Service: **Python 3.11, FastAPI** (3.12 in use – PRODUCT_STATUS §9 #4). Frontend: **React 18 + TypeScript + Vite, shadcn/ui (Tailwind), Apache ECharts**. DB: **PostgreSQL 16**. Packaging: **Docker Compose**.
- ML libraries: scikit-learn, PyOD, XGBoost, PyTorch, SHAP, drain3, python-evtx, pandas/pyarrow. Versions pinned in `requirements.txt`, `pom.xml`, `package-lock.json` and recorded in `manifest.json`.
- Demo machine: ≥ 4 cores, 16 GiB RAM, 20 GiB free, no GPU needed. Browsers Chrome/Edge/Firefox (latest 2 versions), ≥ 1366×768, demo 1920×1080. Deep learning may be trained on a Colab GPU.
- Without Internet: everything except new LLM explanations still works.
- Constraints: public data only; never commit raw data; labels/metadata never features; thresholds chosen on validation only; split by time/host; dashboard numbers from the frozen artifact; online scoring with fallback; secrets only in the server-side `.env`; all High items done before **22:00 30/11/2026 (G4)**.
- Mandatory user documentation: `README.md` (setup, `.env`, `docker compose up`, default accounts, artifact import), `pipeline/README.md`, OpenAPI at `/swagger-ui.html` (spec `/v3/api-docs`), `datasheet.md`, an `/about` page explaining scores, severity, thresholds, metrics, limits of injected data. Must state clearly: the anomaly score is a relative ranking, not a probability of attack; LLM explanations can be wrong, always compare with SHAP.
- Assumptions: A1 BETH downloadable from Kaggle; A2 LMD-2023 downloadable from the authors' repo, otherwise ATLASv2 (TBD-01); A3 EVTX-ATTACK-SAMPLES under GPL-3.0, only scripts are distributed; A4 LLM providers may change model names/quotas/APIs → configured via env and the system runs without an LLM; A5 injected samples may carry source artefacts → FR-DAT-010.

## 4. Actors and roles (SRS 2.3)

| Actor | Permissions |
|---|---|
| Guest | Only the login page and `/actuator/health` |
| VIEWER | Read-only dashboard pages; cannot update alerts, replay, upload or export |
| ANALYST | Reads all business data; changes alert status; exports CSV; requests LLM explanations; replay + attack injection; uploads, views/deletes own jobs. No account management, artifact import or settings changes |
| ADMIN | All ANALYST permissions + account management, artifact import, settings, viewing the audit log |
| INGEST (token) | Only `POST /api/v1/ingest` (Log Sender: `log_sender.py` or any client) |
| RESEARCHER | Runs the pipeline CLI outside the web system; every operation recorded in `manifest.json` |
| ML Service | Internal to the Docker network; only receives requests from the API; no DB access |
| LLM provider | HTTPS; Gemini API by default, Groq/OpenRouter as fallback (TBD-02); only receives anonymized data |

## 5. Functional requirements catalog (58 FRs: 37 High, 20 Medium, 1 Low)

Priority legend: **H** High (core, 100% must pass), **M** Medium (≥ 80% must pass), **L** Low.

### 5.1 AUT – Authentication and authorization (SRS p. 14–19)

| ID | Priority | Key content | Errors/exceptions |
|---|---|---|---|
| FR-AUT-001 Login | H | Password-hash comparison; JWT HS256 access token 60 minutes + HttpOnly refresh-token cookie 24 hours; username 3–32 characters `[a-z0-9._-]`, password 10–128 with letters and digits | `AUTH_INVALID_CREDENTIALS` (does not say which field is wrong); 5 failures/10 minutes → locked 5 minutes `AUTH_LOCKED` 423 |
| FR-AUT-002 Logout/session expiry | H | Revoke the refresh token; reject expired access tokens/revoked refresh tokens; UI goes to `/login` on 401 | `AUTH_TOKEN_EXPIRED` 401; repeated logout idempotent |
| FR-AUT-003 Authorization | H | Server-side role check on every endpoint per Table 72 | `ACCESS_DENIED` 403 + audit; the UI hides buttons but never relies on it |
| FR-AUT-004 Account management | M | ADMIN creates, assigns roles, locks/unlocks, resets passwords; 3 seed accounts created from env when the DB has no users | Duplicate name `INPUT_INVALID`; locking oneself/deleting the last ADMIN `ACCESS_DENIED`; every operation audited |

### 5.2 DAT – Data acquisition and normalization (pipeline, `pipeline.data`; SRS p. 19–33)

Every step reruns with `python -m pipeline.data build --config configs/bench.yaml`; same seed same result. Missing source/wrong structure → stop with an error code, never overwrite the old benchmark. Parquet output in `data/processed/`.

| ID | Priority | Key content | Output / errors |
|---|---|---|---|
| FR-DAT-001 BETH | H | Read the 3 files `labelled_{training,validation,testing}_data.csv` (columns: timestamp, processId, threadId, parentProcessId, userId, mountNamespace, processName, hostName, eventId, eventName, stackAddresses, argsNum, returnValue, args, sus, evil); keep the original split by host | `beth_raw.parquet` (`split`, `label=evil`, `label_sus=sus`); `DATA_SOURCE_MISSING`/`DATA_SCHEMA_MISMATCH` |
| FR-DAT-002 LMD-2023 | H | Labelled CSV (~1.75 million events, 93 columns); Normal→0, EoRS/EoHT→1, keep `label_class`; match published counts ±1% (Normal 1,611,637; EoRS 110,746; EoHT 30,507) or explain | `lmd_raw.parquet`; if TBD-01 = ATLASv2: `ingest --source atlasv2 --scenario s1`, same output contract |
| FR-DAT-003 EVTX | H | Convert the selected `.evtx` files; only the Sysmon channel with Event IDs that occur in LMD-2023; technique assigned from the reviewed `configs/evtx_technique_map.csv` | `evtx_attack.parquet` (`attack_technique`, `attack_tactic`, `sample_file`); broken file → skipped, name printed |
| FR-DAT-004 Normalization | H | Map to `endpoint_event` (§9.1); UTC ms; `event_uid` = SHA-256(source, file, row position) | `endpoint_event.parquet` partitioned by `source_dataset`; missing required fields → dropped, counted in `rejected_rows` (≤ 0.5% per source or explained); two runs give the same hash |
| FR-DAT-005 Anonymization | M | `host_id`, `user` → HMAC-SHA-256 with `ANON_KEY`, truncated to 8 hex, prefix `h_`/`u_`; no reverse table stored | Missing `ANON_KEY` → `CONFIG_INVALID` |
| FR-DAT-006 Windows | H | Sort by (host_id, ts, event_uid); window 50, step 25 within each host; label 1 if it contains ≥ 1 label-1 event | `windows.parquet` (window_id, host_id, event_uids[], keys[], label, split); < 50 events → padded window `<PAD>`, `is_short=true`; no window mixes splits |
| FR-DAT-007 Split | H | BETH keeps the split by host; LMD by time 60/20/20; a split with < 1% of all positives → time blocks (10 blocks, 6/2/2); `split.policy ∈ {host_original, chronological, time_blocks}` | `split_report.json`; `SPLIT_INFEASIBLE` → await MAN-REV-006 |
| FR-DAT-008 Dedup | H | `dup_in_train=true` for test samples duplicating train; event key = SHA-1 of normalized feature fields (no ts, no identifiers); window key = SHA-1 of `keys[]` | Metrics have two variants `full` and `dedup` |
| FR-DAT-009 T3 injection | H | Insert FR-DAT-003 chains into the LMD test set: shift time (seeded) keeping relative spacing, replace host/user with ones present in test, `label=1`, `label_source=injected`; default 3 times/technique; needs TBD-03 | `test_T3.parquet`; technique already in train/val (T1210, T1550.*) → `INJECTION_TECHNIQUE_SEEN` |
| FR-DAT-010 Leakage | H | Injected-vs-benign classifier on non-content features (null pattern of 20 fields, string lengths, Δt to the previous event on the same host, hour of day), 5-fold CV | `leakage_report.json` (AUC mean ± std, top features, verdict): ≤ 0.75 PASS; 0.75–0.90 WARN; > 0.90 FAIL → mitigate, rerun; still FAIL → `leakage_flag=true` (MAN-REV-005) |
| FR-DAT-011 Datasheet | M | `datasheet.md`, `bench_stats.json`: sources, licenses, URLs, checksums, event counts by source/split/label/event_category, duplicate rate, split policy, leakage result, ATT&CK mapping, limitations | Every number generated automatically; missing → "N/A" |

### 5.3 MDL – Training and evaluation (`pipeline.models`; SRS p. 33–45)

Command: `python -m pipeline.models run --config configs/exp.yaml`. A failing/ineligible model → N/A with a reason, other models continue.

**Three scenarios** (Table 24):

| ID | Data | Split / threshold | Question |
|---|---|---|---|
| T1 | Track W: LMD-2023 | By time 60/20/20 (or blocks); P1 | RQ1, RQ2 |
| T2 | Track L: BETH | Original split by host (test = unseen hosts); P2; supervised models N/A | Generalization to unseen Linux hosts |
| T3 | Track W: T1 test ∪ injected EVTX samples | Uses T1's models and thresholds as is | RQ3 (Detected/Missed heatmap) |

**Models and default hyperparameters** (Table 23):

| Model | Type | Hyperparameters |
|---|---|---|
| `iforest` | Unsupervised | n_estimators=200, max_samples=256, contamination='auto' |
| `pca` | Unsupervised | 95% variance; score = squared reconstruction error; StandardScaler |
| `rf` | Supervised | n_estimators=300, class_weight='balanced_subsample', min_samples_leaf=2 |
| `xgb` | Supervised | n_estimators=400, max_depth=6, learning_rate=0.1, subsample=0.8, scale_pos_weight=neg/pos, tree_method='hist' |
| `deeplog` | Semi-supervised (normal data only) | Embedding 32, 2-layer LSTM 64, h=10, g=9, batch 1,024, Adam 1e-3, ≤ 10 epochs |
| `lstm_sup` | Supervised (LogRobust-style) | Embedding 32, BiLSTM 64 + attention, window 50, BCE pos_weight, batch 256, Adam 1e-3, ≤ 10 epochs, early stopping after 3 epochs |
| `ensemble` | Combination | Weighted average of ECDF scores; weight grid per FR-MDL-005 |

**Applicability by scenario** (Table 106): unsupervised – T1 yes, T2 yes (P2), T3 uses T1's τ; supervised (rf, xgb, lstm_sup) – T1 yes, T2 N/A `NO_POSITIVE_IN_TRAIN`, T3 yes; DeepLog – trained only on label-0 windows; ensemble – T1 weight grid, T2 uniform weights, T3 T1's weights; SHAP – XGBoost (T1, T3), Isolation Forest (T2); per-technique Recall – T3 only; LLM – top-50 highest-scoring alerts per scenario.

| ID | Priority | Key content | Verification / errors |
|---|---|---|---|
| FR-MDL-001 Features | H | Fit on train only: (a) tabular features; (b) TF-IDF character 3–5-grams of `command_line`, 500 dimensions; (c) rarity of parent→child pairs and `process_name` (log train frequency); (d) log key = (`event_code`, `process_name` in the train top-200, otherwise `OTHER`) | `feature_pipeline.joblib`; feature list in `manifest.json`; forbidden field → `FEATURE_FORBIDDEN` |
| FR-MDL-002 Classic | H | iforest, pca (train only), rf, xgb (train labels) | `.joblib`, training time; T2 rf/xgb N/A `NO_POSITIVE_IN_TRAIN` |
| FR-MDL-003 Sequence | H | DeepLog (next-key prediction, h=10, top-g=9, only label-0 train windows); lstm_sup (BiLSTM + attention, window 50); early stopping on val AUC-PR, ≤ 10 epochs | `.pt`, key vocabulary; DeepLog window score = share of actual keys outside the top-g; event score = max over the windows containing it (implemented causally, PRODUCT_STATUS §9 #6); > 30 minutes/seed → `TIMEOUT`, best checkpoint used |
| FR-MDL-004 ECDF + threshold | H | ECDF of validation scores (table of 1,001 quantiles) → [0,1]; P1 (val ≥ 30 positives): τ maximizing F1; P2: τ = 99th percentile (FPR 1%) | τ + policy for each (scenario, model, seed); T3 uses T1's τ; calibration never reads test |
| FR-MDL-005 Ensemble | H | Weighted average of the normalized scores of available models; P1: grid w ∈ {0; 0.25; 0.5; 0.75; 1} (sum 1) maximizing val AUC-PR; P2: uniform weights | N/A models removed from the grid; all w = 0 → uniform; recomputed scores error < 1e-6 |
| FR-MDL-006 Metrics | H | For each (scenario, model, seed, full/dedup): Precision, Recall, F1, FPR, Specificity, AUC-ROC, AUC-PR, Precision@100, training time, inference per 1,000 samples; T3 adds per-technique Recall; ROC, PR, confusion matrices at 101 thresholds 0.00–1.00 | `metrics.json`, `curves/*.csv`, `confusion_grid.csv`; zero denominator → N/A; `tools/verify_metrics.py` error < 1e-6 |
| FR-MDL-007 Multiple seeds | H | Seeds {13, 42, 2026}; mean ± std; online uses seed 42 (auto selection by validation available, PRODUCT_STATUS §9 #12) | `aggregate` key; failing seed → aggregate the rest, record `n_seeds` |
| FR-MDL-008 Ablation | M | Each model, uniform ensemble, optimal ensemble, leave-one-out, on T1 and T3 | `ablation.json` |
| FR-MDL-009 Artifact | H | `artifacts/<run_id>/` per DR-03 + `manifest.json` + `model_registry.json` | `<run_id>.tar.gz` + SHA-256; missing files → `ARTIFACT_INCOMPLETE`; `validate_artifact.py` PASS; the ML Service starts with only the artifact folder |

### 5.4 XAI – Explanations and ATT&CK (SRS p. 45–51)

| ID | Priority | Key content | Verification / errors |
|---|---|---|---|
| FR-XAI-001 SHAP top-5 | H | TreeSHAP XGBoost (T1, T3), Isolation Forest (T2); top-5 by \|contribution\| (readable name, value, signed contribution) for events above τens | `shap_topk.parquet` / JSON with 5 elements; sum of SHAP + base = output, error < 1e-3 (sample of 100); Vietnamese names from `feature_labels.vi.json`; none → `explanation_status=N/A` |
| FR-XAI-002 ATT&CK | H | ≤ 3 candidate techniques by priority: (1) injected label HIGH; (2) original LMD label (EoRS→T1210; EoHT→T1550.002, T1550.003) MEDIUM; (3) reviewed `configs/attack_rules.yaml` LOW; no match → UNKNOWN | `attack_candidates[]` (technique_id, name, tactic, confidence, source); technique outside the catalog → dropped + warning; always a link to attack.mitre.org; example rule: Event ID 10 accessing lsass.exe → T1003.001 LOW |
| FR-XAI-003 LLM | M | Vietnamese explanations; versioned prompt; input only anonymized fields, top-5 SHAP, technique, scores; JSON `{summary, reasons[], suggested_actions[], cited_features[]}`; precompute top-50 per scenario, on demand for other alerts; cache `(alert_id, prompt_version, llm_model)` | Error/quota/> 20 seconds → `LLM_UNAVAILABLE`/`LLM_QUOTA_EXCEEDED`, SHAP still shown, ≤ 1 automatic retry; invalid schema → `LLM_OUTPUT_INVALID`, not stored; top-50 shown without network calls; ≤ 10 new calls/minute/user; key never exposed to the browser. Field rules: input ≤ 4,000 tokens, summary ≤ 120 words, temperature 0.2 |
| FR-XAI-004 Faithfulness | M | faithfulness = \|cited ∩ top-5 SHAP\| / \|cited\|; < 0.6 → "explanation may not be faithful" label | Empty citations → 0 + label; report the mean and distribution over the top-50 |

### 5.5 ING – Ingestion and scoring (all High; SRS p. 51–58)

| ID | Key content | Verification / errors |
|---|---|---|
| FR-ING-001 Artifact import | ADMIN imports a valid artifact folder via the job `POST /api/v1/admin/imports`; idempotent by SHA-256; set active only after a fully successful import | `ArtifactImport` (status, record counts per table); duplicate `IMPORT_DUPLICATE` 409; version other than 1.0 `IMPORT_VERSION_MISMATCH` 422; failure midway rolls back, keeps the old artifact; after import, the Comparison page = `metrics.json` |
| FR-ING-002 Ingest | `POST /api/v1/ingest`, header `X-Ingest-Token`, body `{track, events[]}`, batches of 1–500 events, ≤ 2 MiB; each event validated; valid ones stored with `scenario=LIVE`; `ts` at most 24 hours in the future | 202 `{accepted, rejected[], event_uids[]}`; wrong token 401; oversized batch `INPUT_INVALID` 413 (implemented as `PAYLOAD_TOO_LARGE`, §9 #7); bad events → `rejected[]` (index + reason); existing `event_uid` → skipped (idempotent) |
| FR-ING-003 Scoring | Send batches to ML `POST /predict`; return per-model normalized scores, ensemble, label by τens, top-5 SHAP; use exactly the active artifact's transforms/ECDF/weights/thresholds; sequence models: buffer of 50 keys per host, DeepLog needs ≥ 10, lstm_sup needs 50, not enough → excluded from the ensemble with renormalized weights | Track without models `MODEL_NOT_AVAILABLE` 422; online scores of tabular models = `predictions.parquet` with error < 1e-6 |
| FR-ING-004 Fallback | ML does not answer within **200 ms**/batch or fails → precomputed score by `event_uid`, `score_source=PRECOMPUTED`; none → `score_status=UNSCORED`, retried exactly once after 5 seconds | Stop the ml container during replay: the dashboard still has PRECOMPUTED alerts; restart → ONLINE within 30 seconds |
| FR-ING-005 Severity + grouping | Anomalous when s ≥ τens; m = (s − τens)/(1 − τens); Low (m < 0.25), Medium (< 0.5), High (< 0.75), Critical (≥ 0.75); raised to at least High when there is a HIGH technique in the Credential Access or Lateral Movement tactic; consecutive anomalies on the same host ≤ 60 seconds apart are grouped into one alert | `Alert` (host_id, first_ts, last_ts, event_count, max_score, severity, techniques[], status=NEW); UNSCORED creates no alert; 30 seconds → 1 alert, 90 seconds → 2 |
| FR-ING-006 Real time | STOMP: `/topic/events` (≤ 4 times/second), `/topic/alerts`, `/topic/replay/{sessionId}` for authenticated users | Disconnect: client backoff 1–2–4–8 seconds (≤ 30) + REST reload; new alerts appear within **2 seconds** (p95) |

### 5.6 RPL – Replay and attack injection (all High; SRS p. 58–62)

| ID | Key content | Verification / errors |
|---|---|---|
| FR-RPL-001 Replay session | ANALYST creates a session for scenario T1/T2/T3, speed {1, 10, 50, 100}×, mode {ONLINE, PRECOMPUTED}; Play, Pause, Stop, Seek (%), change speed; emits by Δt/speed into the FR-ING-003..006 flow | 100× ≥ 100 events/second; Pause ≤ 1 second; Seek 50% → nearest event; wrong command `REPLAY_INVALID_STATE` 409; at most 1 running session per user, 2 per system |
| FR-RPL-002 Attack injection | Pick a scenario from the attack library (`attack_library.json`, T3 injection chains, one technique each), inject into a PLAYING/PAUSED track-W session, shift time to the current simulated time, replace the host with the one the user chose | `label_source=injected_live`; alert labelled "Injected attack"; T1003.001 at 10× → alert within 5 seconds if detected, otherwise "missed" on the timeline; track L → `REPLAY_INJECT_UNSUPPORTED` 422 |
| FR-RPL-003 Source restriction | Only replay `split=test` events of the active artifact | Other split → `REPLAY_SOURCE_FORBIDDEN` 403; 100% of replayed event_uids belong to test |

### 5.7 Dashboard (SRS p. 62–87)

| ID | Priority | Key content | Verification |
|---|---|---|---|
| FR-OVR-001 KPIs | H | Total events, count + % anomalous, alerts by status, number of hosts; labelled scenarios: ensemble Precision, Recall at τens | Match direct DB counts; P/R match `metrics.json`; N/A explained; empty with guidance |
| FR-OVR-002 Timeline | H | Events and anomalies per bucket 1 minute/5 minutes/1 hour/1 day (≤ 500 points, bucket grows automatically); brush/zoom; Critical markers | Brushing updates KPIs and top-N |
| FR-OVR-003 Distribution/top-N | M | Severity donut, top-5 hosts by risk score, top-5 techniques, 10 latest alerts | Clicking T1003.001 opens the filtered Alerts page |
| FR-ALT-001 List | H | Paging 20/50/100; sort by time/score; filters scenario, time, host, severity, status, technique, top-contributing model, score source; full-text search in `process_name`/`command_line`; columns: time, host, severity (colour + text), score, event count, techniques, status, score source; filters in the URL | "Critical + T1003.001" returns only alerts matching both; 1 million events meets NFR-PERF-001; invalid filter `INPUT_INVALID` keeps the previous filter |
| FR-ALT-002 Details | H | Drawer: member events (normalized fields + `raw_message`), per-model scores + ensemble, SHAP top-5, techniques + confidence + MITRE link, LLM explanation + faithfulness badge, 10 events before/after on the same host, true label if any; URL has `alertId` | Overview → Critical in ≤ 3 clicks; missing elements → N/A with a reason; `NOT_FOUND` |
| FR-ALT-003 Triage | M | ANALYST/ADMIN change status per §6.1, note ≤ 500 characters, batch ≤ 100; audit of who/when/old/new; publish `/topic/alerts` | NEW→ACK→RESOLVED ok; RESOLVED→NEW rejected `ALERT_INVALID_STATE`; VIEWER 403 |
| FR-ALT-004 CSV export | M | Current filter, UTF-8 with BOM, ≤ 100,000 rows; cells starting with `=`,`+`,`-`,`@` get a `'` prefix; name `alerts_<scenario>_<yyyyMMddHHmm>.csv`; columns per §9.5 | Rows = alerts; opens with correct Vietnamese in Excel; exceeded → `EXPORT_TOO_LARGE` 413 |
| FR-HST-001 Host list | M | Host (anonymized), OS, events, open alerts, highest severity, last seen, risk score = round(100 × max ensemble score in the range); sort by any column | Score matches the formula; clicking a host opens its timeline |
| FR-HST-002 Host timeline | M | Scatter of ensemble scores over time, coloured by severity + the host's alert list; ≤ 5,000 points, sampling keeps every anomalous point | `NOT_FOUND` |
| FR-CMP-001 Metric table | H | Rows = models, columns = Precision, Recall, F1, FPR, AUC-ROC, AUC-PR, P@100, training time, inference/1,000; mean ± std + n_seeds; best in bold; N/A with a reason; states P1/P2; choose scenario + variant full/dedup | Matches `metrics.json` to 4 digits |
| FR-CMP-002 ROC/PR/CM | H | Overlaid ROC, PR, per-model toggles, AUC in the legend; confusion matrix per model at τ | AUC matches `metrics.json` |
| FR-CMP-003 Threshold slider | M | 0.00–1.00 step 0.01; updates CM, P, R, F1, FPR from `confusion_grid.csv` without calling models; τ marker | At τ (rounded to the grid) matches the FR-CMP-002 CM |
| FR-ATK-001 Count heatmap | M | Tactic columns per the Enterprise Matrix; technique cells with ≥ 1 alert (confidence ≥ MEDIUM); log colour scale; tooltip with ID, name, tactic, count | Clicking T1059.001 opens filtered Alerts, row count = count in the cell; empty with explanation |
| FR-ATK-002 Detected/Missed T3 | M | For each injected technique: ensemble Recall; green ≥ 0.5, yellow 0 < R < 0.5, red 0; flag when `leakage_flag=true`; detected/total | Matches the `per_technique` key of `metrics.json` |
| FR-UPL-001 Upload | M | UTF-8 CSV (with or without BOM), comma, ≤ 50 MiB, ≤ 200,000 rows, all required columns (§9.3); track W/L or detected from `os_family`; per-row errors (first ≤ 100 rows) | `UPLOAD_TOO_LARGE` 413; `UPLOAD_SCHEMA_INVALID` 422; > 20% bad rows → REJECTED, otherwise bad rows dropped; `samples/upload_valid.csv` accepted; missing `ts` rejected naming the column |
| FR-UPL-002 Async analysis | M | Scored in batches of 5,000 rows via ML (implemented as 500, §9 #8); progress at least every 2 seconds; alerts per FR-ING-005; results in scenario `UPLOAD-<jobId>` | ML fails 3 times in a row → FAILED, keeps what was scored; 200,000 rows ≤ 5 minutes |
| FR-UPL-003 View/clean up | M | List the user's jobs, open results on Overview/Alerts; auto-deleted after 7 days or when the creator/ADMIN deletes | Deleting a RUNNING job `JOB_INVALID_STATE` 409; after deletion, querying the job's scenario = 0 rows |
| FR-BEN-001 Statistics | M | Per source: license, URL, events, positive rate, event_category distribution, hosts; per scenario: size, train/val/test positive rates, time range, duplicate rate | Matches `bench_stats.json`; missing → N/A |
| FR-BEN-002 Datasheet/leakage | M | Render `datasheet.md`; PASS/WARN/FAIL verdict, AUC ± std, top features; sample file → technique table | Matches `leakage_report.json` |
| FR-SET-001 Severity thresholds | M | ADMIN edits b1/b2/b3 (default 0.25/0.5/0.75; 0 < b1 < b2 < b3 < 1) and the grouping window (default 60 seconds, 10–600) | Applies to alerts created after saving; setting b3 = 0.6 → a new alert with m = 0.65 is Critical, old alerts unchanged; violations `INPUT_INVALID`; audited |
| FR-SET-002 Light/dark | L | Light/dark/system, stored in the browser; charts switch palettes | Reload keeps the choice; contrast meets NFR-USB-002; verified by Demo |

## 6. State machines (SRS 3.16)

Transitions not in the table are rejected without writing data; a request to move into the current state is idempotent.

### 6.1 Alert

| From | Event | To | Actor / condition |
|---|---|---|---|
| (new) | First anomalous event | NEW | System (FR-ING-005) |
| NEW | Acknowledge | ACKNOWLEDGED | ANALYST, ADMIN |
| NEW, ACKNOWLEDGED | Close | RESOLVED | ANALYST, ADMIN; note recommended |
| NEW, ACKNOWLEDGED | Mark as false positive | FALSE_POSITIVE | ANALYST, ADMIN; **note required** |
| NEW, ACKNOWLEDGED | New anomaly on the same host within the grouping window | (unchanged) | System updates last_ts, event_count, max_score |
| RESOLVED, FALSE_POSITIVE | Any transition request | (rejected) | `ALERT_INVALID_STATE`; new events on the same host create a new alert |

### 6.2 UploadJob

| From | Event | To | Condition |
|---|---|---|---|
| (new) | File uploaded successfully | VALIDATING | FR-UPL-001 |
| VALIDATING | Valid (row errors ≤ 20%) | QUEUED | ≥ 1 valid row |
| VALIDATING | Invalid (> 20% or missing columns) | REJECTED | Store the reason + error list |
| QUEUED | The worker picks the job | RUNNING | At most 1 running job at a time |
| RUNNING | All batches done | COMPLETED | Every valid row scored or UNSCORED |
| RUNNING | ML fails 3 times in a row | FAILED | Keep the scored data |
| COMPLETED, FAILED, REJECTED | Delete / older than 7 days | (data deleted) | Creator, ADMIN; RUNNING cannot be deleted (`JOB_INVALID_STATE`) |

### 6.3 ReplaySession

| From | Command/event | To | Condition |
|---|---|---|---|
| (new) | Create session | READY | FR-RPL-001, FR-RPL-003 |
| READY, PAUSED | Play | PLAYING | – |
| PLAYING | Pause | PAUSED | Stops within ≤ 1 second |
| PLAYING, PAUSED | Seek, change speed, Inject | (unchanged) | Inject only for track W |
| PLAYING | Out of data | FINISHED | – |
| READY, PLAYING, PAUSED | Stop | STOPPED | – |
| FINISHED, STOPPED | Any command | (rejected) | `REPLAY_INVALID_STATE`; create a new session to replay |

Sessions are auto-removed 2 hours after stopping.

## 7. Permission matrix (Table 72) and CRUD

| Resource / operation | Guest | VIEWER | ANALYST | ADMIN | INGEST |
|---|---|---|---|---|---|
| Login, `/actuator/health` | ✓ | ✓ | ✓ | ✓ | – |
| View Overview, Alerts, Hosts, Comparison, ATT&CK, Benchmark | – | ✓ | ✓ | ✓ | – |
| Change alert status; export CSV | – | – | ✓ | ✓ | – |
| Request a new LLM explanation | – | – | ✓ | ✓ | – |
| Create/control replay sessions; inject attacks | – | – | ✓ | ✓ | – |
| Upload files; view/delete own jobs | – | – | ✓ | ✓ | – |
| Manage accounts; import artifacts; settings (PUT); view audit | – | – | – | ✓ | – |
| `POST /api/v1/ingest` | – | – | – | – | ✓ |

Missing authentication → 401 (`AUTH_TOKEN_EXPIRED` / `AUTH_INVALID_CREDENTIALS`); missing permission → 403 `ACCESS_DENIED` + audit. The ML Service publishes no port to the host.

CRUD and retention (3.15, 4.5): Users are never hard-deleted, only locked. Event/Prediction/MetricResult/Curve/ModelRegistry from an artifact are immutable (never edited; deleted when ADMIN removes an inactive artifact). New scores create new Prediction records. Alerts: created by the system; ANALYST/ADMIN edit status + note; never deleted (history). Explanations: a new prompt version creates a new record. Settings: initialized with defaults, edited by ADMIN. AuditLog: never edited, kept **30 days**. LIVE events kept **7 days**; uploads **7 days** or until deleted; ReplaySessions auto-removed **2 hours** after stopping; operational logs **7 days**. API keys and passwords are never stored in the DB, logs or exported files.

## 8. Error codes (SRS 3.18)

| Code | HTTP | Condition | Recovery | FR |
|---|---|---|---|---|
| AUTH_INVALID_CREDENTIALS | 401 | Wrong username/password or invalid token | Generic message | AUT-001 |
| AUTH_LOCKED | 423 | 5 failures/10 minutes | Locked 5 minutes; ADMIN can unlock | AUT-001 |
| AUTH_TOKEN_EXPIRED | 401 | Access expired / refresh revoked | Back to the login page | AUT-002 |
| ACCESS_DENIED | 403 | Missing permission / forbidden operation | Rejected, audited, no data change | AUT-003/004 |
| NOT_FOUND | 404 | ID does not exist | No data returned | ALT-002, HST-002 |
| INPUT_INVALID | 400/413 | Wrong parameters, filters, batches, settings | Return the list of bad fields; keep old data | ING-002, ALT-001, SET-001 |
| CONFIG_INVALID | – | Wrong pipeline/env config | Stop the step, print guidance | DAT-005, MDL-001 |
| DATA_SOURCE_MISSING | – | Missing file / checksum mismatch | Re-download per MAN-DATA; never overwrite | DAT-001..003 |
| DATA_SCHEMA_MISMATCH | – | Missing columns/wrong types | Stop, print missing columns | DAT-001..004 |
| SPLIT_INFEASIBLE | – | Cannot split | Await MAN-REV-006 | DAT-007 |
| INJECTION_TECHNIQUE_SEEN | – | Injected technique already in train/val | Remove from T3, update TBD-03 | DAT-009 |
| FEATURE_FORBIDDEN | – | Features contain a forbidden field | Stop, fix the config | MDL-001 |
| ARTIFACT_INCOMPLETE | – | Artifact missing files | Do not package; rerun the missing step | MDL-009 |
| IMPORT_DUPLICATE | 409 | SHA-256 already imported | Not re-imported; the old version can be re-activated | ING-001 |
| IMPORT_VERSION_MISMATCH | 422 | Contract ≠ 1.0 | Re-export the artifact | ING-001 |
| MODEL_NOT_AVAILABLE | 422 | Track has no models | Choose another track / import an artifact | ING-003 |
| ML_SERVICE_UNAVAILABLE | 503 | ML error or > 200 ms/batch | Use precomputed scores | ING-004, UPL-002 |
| LLM_UNAVAILABLE | 503 | LLM error or > 20 seconds | Show SHAP, allow manual retry | XAI-003 |
| LLM_QUOTA_EXCEEDED | 429 | Provider quota exceeded or 10 calls/minute/user | Respect Retry-After; use cache | XAI-003 |
| LLM_OUTPUT_INVALID | 502 | Output fails the JSON schema | Not stored; retry once | XAI-003 |
| REPLAY_INVALID_STATE | 409 | Command in the wrong state / too many sessions | Session unchanged | RPL-001 |
| REPLAY_INJECT_UNSUPPORTED | 422 | Injection into a track-L session | Use a T1/T3 session | RPL-002 |
| REPLAY_SOURCE_FORBIDDEN | 403 | Replaying a split other than test | Rejected | RPL-003 |
| ALERT_INVALID_STATE | 409 | Forbidden status transition | Unchanged | ALT-003 |
| EXPORT_TOO_LARGE | 413 | Export > 100,000 rows | Narrow the filter | ALT-004 |
| UPLOAD_TOO_LARGE | 413 | > 50 MiB or > 200,000 rows | Split the file | UPL-001 |
| UPLOAD_SCHEMA_INVALID | 422 | Missing required columns / wrong encoding | Fix per §9.3 | UPL-001 |
| JOB_INVALID_STATE | 409 | Operation in the wrong job state | Wait for the job to finish | UPL-003 |

N/A (with a reason such as `NO_POSITIVE_IN_TRAIN`), `TIMEOUT`, `UNSCORED` are **data states**, not API errors.

Common error format (RFC 9457 Problem Details):

```json
{ "code": "INPUT_INVALID", "status": 400, "message": "Invalid parameters",
  "details": [ { "field": "events[3].ts", "reason": "missing" } ], "traceId": "8f2c1e0a..." }
```

**Shared input field rules (Table 7)**: AUT (username 3–32 `[a-z0-9._-]`, password 10–128 with letters and digits, JWT HS256 60 minutes, refresh 24 hours, ingest token 32–64 characters); DAT (files in `data/raw/<source>/`, SHA-256 matching `data/raw/CHECKSUMS.txt`, YAML valid per `configs/schema/*.json`); MDL (seed ∈ {13, 42, 2026}, hyperparameters per Table 23 or deviation recorded in the manifest); XAI (prompt with `prompt_version`, input ≤ 4,000 tokens, output matching the JSON schema, summary ≤ 120 words, temperature 0.2); ING (batch 1–500, ≤ 2 MiB, ts ≤ 24 hours in the future, artifact contract 1.0); RPL (scenario ∈ {T1,T2,T3}, speed ∈ {1,10,50,100}, seekPercent 0–100); FLT (from < to, range ≤ 90 days, size ∈ {20,50,100}, sort by allowed columns, search ≤ 200 characters); ALT (note ≤ 500, batch ≤ 100); UPL (UTF-8, comma, ≤ 50 MiB, ≤ 200,000 rows); SET (0 < b1 < b2 < b3 < 1; grouping window 10–600 seconds).

## 9. Data and contracts (SRS chapter 4)

### 9.1 DR-01 `endpoint_event` (section 4.6)

| Field | Meaning | BETH | LMD-2023 (Sysmon) | EVTX samples | Feature? |
|---|---|---|---|---|---|
| event_uid | Deterministic identifier | generated | generated | generated | No |
| ts | UTC time | timestamp (relative seconds) + anchor recorded in the datasheet | UtcTime, SystemTime | TimeCreated | Derived only (hour, gaps) |
| host_id | Machine (anonymized `h_xxxxxxxx`) | hostName | Computer | chosen test host | No |
| os_family | windows / linux | linux | windows | windows | No (selects the track) |
| log_channel | sysmon / security / ebpf | ebpf | sysmon | sysmon | No |
| event_category | process, network, file, registry, dns, auth, system | derived from eventName | derived from EventID (Table 77) | as LMD | Yes |
| event_code | Original log key | eventName | EventID | EventID | Yes |
| user | User (`u_xxxxxxxx`) | userId | User | chosen test user | Derived only (privilege) |
| process_name | Process | processName | basename of Image | as LMD | Yes (frequency, top-200) |
| parent_process_name | Parent process | looked up via parentProcessId (if any) | basename of ParentImage | as LMD | Yes (pair rarity) |
| command_line | Arguments | args | CommandLine | as LMD | Yes (TF-IDF, length, entropy) |
| target | Target | args (file/address) | TargetFilename, DestinationIp:Port, TargetImage, QueryName | as LMD | Yes (port, system path) |
| outcome | Result | sign of returnValue | – | – | Yes |
| num_args | Number of arguments | argsNum | number of CommandLine tokens | as LMD | Yes |
| raw_message | Shortened original | CSV row | JSON of the fields | XML/JSON | Forbidden |
| label | Numeric label | evil | class ≠ Normal → 1 | 1 | Forbidden |
| label_class | Detailed label | sus/evil | Normal/EoRS/EoHT | technique | Forbidden |
| label_source | Label source | original | original | injected | Forbidden |
| attack_technique, attack_tactic | ATT&CK | – | mapped (FR-XAI-002) | mapping table | Forbidden |
| source_dataset, split, scenario | Metadata | beth | lmd2023 | evtx_attack | Forbidden |

Required fields after mapping: `ts`, `host_id`, `os_family`, `log_channel`, `event_code`. Besides the Forbidden fields, never use as features: `EventRecordID`, `ProcessId`, `ProcessGuid`, `ParentProcessId`, `ParentProcessGuid`, `ThreadID`, `LogonId`, `LogonGuid`, `processId`, `threadId`, `stackAddresses`, `event_uid`, `host_id` (BR-03). BETH alone may use derived flags: `processId ∈ {0,1,2}`, `parentProcessId ∈ {0,1,2}`, `userId < 1000`, `mountNamespace = 4026531840`.

`event_uid` = SHA-256 hex (64 characters) of `source_dataset|source_file|row_or_record_id`. Times `timestamptz` UTC; scores `double precision`.

Table 77 – Sysmon Event ID → event_category: 1 Process Create → process; 2 File creation time changed → file; 3 Network connection → network; 4 Sysmon service state → system; 5 Process terminated → process; 7 Image loaded → process; 10 Process access → process; 11 File create → file; 12, 13 Registry → registry; 16 Sysmon config change → system; 17, 18 Pipe → process; 22 DNS query → dns; 23 File delete → file; 255 Error → system.

### 9.2 Other core field dictionary (section 4.2)

`Event.label` 0/1 or null (null for LIVE/UPLOAD, never a feature); `Event.label_source` ∈ original, injected, injected_live; `Event.split` ∈ train, val, test (null for LIVE/UPLOAD); `Event.scenario` ∈ T1, T2, T3, LIVE, UPLOAD-<jobId>; `Event.score_status` ∈ SCORED, PENDING, UNSCORED; `Prediction.score_norm` [0,1]; `Prediction.score_source` ∈ ONLINE, PRECOMPUTED; `ModelRegistry.tau` [0,1]; `Alert.severity` ∈ LOW, MEDIUM, HIGH, CRITICAL; `Alert.status` per §6.1; `Explanation.shap_top5` array of 5 `{feature, label_vi, value, contribution}`; `Explanation.llm_text` `{summary, reasons, suggested_actions, cited_features}`; `Explanation.faithfulness` [0,1]; `AttackCandidate.confidence` ∈ HIGH, MEDIUM, LOW; `User.password_hash` BCrypt cost ≥ 10; `ArtifactImport.sha256` unique.

Logical model (Figure 5): User(id, username, password_hash, role, enabled) 1–n ReplaySession, UploadJob, AuditLog; ArtifactImport(id, run_id, sha256, contract_version, active, status) 1–n ModelRegistry, MetricResult, Event(T1–T3); ModelRegistry(model_id, track W/L, family classic/sequence/ensemble, tau, threshold_policy P1/P2) 1–n Prediction, MetricResult, Curve; Event 1–n Prediction, 0..3 AttackCandidate, belongs to 0..1 Alert; Alert(id, host_id, scenario, first_ts, last_ts, event_count, max_score, severity, status) has 1..n Event, 0..n Explanation; Explanation(alert_id/event_uid, shap_top5 JSONB, llm_text JSONB, prompt_version, llm_model, faithfulness); AttackTechnique(technique_id, name, tactic) 1–n AttackCandidate(event_uid, technique_id, confidence, source); Prediction(event_uid, model_id, score_raw, score_norm, is_anomaly, score_source); MetricResult(scenario, variant, model, metric, mean, std, n_seeds, status OK/N_A); Curve(scenario, model_id, type ROC/PR/CONF_GRID, points JSONB); ReplaySession(id, owner, scenario, speed, scoring_mode, state, cursor); UploadJob(id, owner, file_name, rows, state, progress); AuditLog(actor, action, target, before/after, ts). Physical schema via Flyway, keeping the field names.

Three-level data validation: file/batch (format, encoding, size, columns, checksum) → record (type, domain, required, time) → dataset (disjoint splits, unique event_uid, positive rate, leakage). Errors record position + type + how to fix; a bad record does not break others unless a threshold is exceeded. Every score/metric/alert is traceable to run_id, model version, seed, data hash; every multi-table write in a transaction.

### 9.3 DR-02 CSV upload (section 4.7)

UTF-8 (with or without BOM), comma, first row = `endpoint_event` field names. **Required**: `ts` (ISO 8601 with time zone or epoch ms), `host_id`, `os_family`, `log_channel`, `event_code`. **Recommended**: `event_category`, `user`, `process_name`, `parent_process_name`, `command_line`, `target`, `num_args`. `label` only for comparison, never used for scoring. Unknown columns are ignored and listed in the report. `event_uid` is regenerated server-side.

### 9.4 DR-03 Artifact (section 4.8)

`artifacts/<run_id>/`, `run_id` = `yyyyMMdd-HHmm-<gitShort>`, contract **1.0**, zstd Parquet tables, small UTF-8 JSON/CSV files, checked by `tools/validate_artifact.py`. Detailed contract: `docs/contracts/ARTIFACT_CONTRACT.md`.

| File | Content |
|---|---|
| `manifest.json` | run_id, contract_version, created_at, git_commit, data_sha256{}, seeds[], libs{}, features[], policies{} |
| `model_registry.json` | [{model_id, track, family, tau, policy, weights?, files[]}] |
| `models/<track>/` | feature_pipeline.joblib, iforest.joblib, pca.joblib, rf.joblib, xgb.joblib, deeplog.pt, lstm_sup.pt, key_vocab.json, ecdf.json, ensemble.json |
| `events/<scenario>.parquet` | Test events per `endpoint_event` |
| `predictions/<scenario>.parquet` | event_uid, model_id, seed, score_raw, score_norm, is_anomaly |
| `metrics.json` | per (scenario, variant, model, seed) + `aggregate` + `per_technique` (T3) |
| `curves/<scenario>_<model>_{roc,pr}.csv`, `confusion_grid.csv` | Curves, 101-threshold grid |
| `ablation.json`, `shap_topk.parquet`, `attack_candidates.parquet` | Ablation, SHAP, ATT&CK |
| `llm_explanations.jsonl` | Top-50 per scenario, with prompt_version, faithfulness |
| `bench_stats.json`, `leakage_report.json`, `split_report.json`, `datasheet.md` | Benchmark |
| `attack_library.json` | Injection chains used by FR-RPL-002 |

### 9.5 Reports and exports (sections 4.9–4.10)

Alert CSV columns: `alert_id, scenario, host_id, first_ts, last_ts, event_count, max_score, severity, status, techniques, score_source, note`. Model comparison table (mean ± std, T1/T2/T3, full/dedup) from `metrics.json`; ROC/PR figures generated by `tools/make_figures.py` from `curves/`; ablation table; T3 heatmap; datasheet.

AuditLog records: successful/failed logins, account locks, account management, artifact imports, settings changes, alert status changes, permission denials (403), upload job creation/deletion, replay session creation, attack-injection commands. Each record: time, actor, action, target, before/after values, IP, traceId. Every table/figure in the report states the run_id that produced it.

## 10. External interfaces (SRS chapter 5)

- Vietnamese-language SPA; left navigation; top bar: scenario selector, time range, connection state, account. SOC-style dark default. Severity: Critical red, High orange, Medium yellow, Low blue (colour + text). Every page has loading/empty/error states; N/A explained; times UTC+07:00 with a UTC tooltip.
- 11 pages and REST/STOMP details: see `FRONTEND_BACKEND_MAPPING.md`.
- REST: prefix `/api/v1`, JSON UTF-8, ISO 8601 UTC, paging `?page=0&size=20&sort=ts,desc`, OpenAPI 3 at `/v3/api-docs`.
- Deployment (Figure 6): containers `web` (nginx + React build, proxies `/api`, `/ws`), `api` (Spring Boot), `ml` (FastAPI, internal), `db` (PostgreSQL 16); read-only `/artifacts` volume for ml; api calls ml over HTTP JSON with timeouts of **200 ms** (`/predict`) and **25 seconds** (`/explain`). Ports: web 8080, api 8081 (PRODUCT_STATUS §9 #2); `ML_SERVICE_URL=http://ml:8000`.
- WebSocket authenticated with the access token in the CONNECT frame. Data sent to the LLM contains only anonymized fields, never true labels; 429 → respect Retry-After.

## 11. Non-functional requirements (SRS chapter 6)

| ID | Requirement | Threshold / verification |
|---|---|---|
| NFR-PERF-001 | Dashboard API | ≤ 3 million events, 5 concurrent users: p95 ≤ 1.5 seconds for `/overview`, `/timeline`, `/alerts` (50 rows), `/metrics`; load test k6/JMeter |
| NFR-PERF-002 | Online scoring | Batch of 50 events p95 ≤ 200 ms; `bench_predict.py` |
| NFR-PERF-003 | Replay | 100×: ≥ 100 events/second for 10 minutes, no lost events, UI ≥ 30 fps |
| NFR-PERF-004 | Upload | 200,000 rows ≤ 5 minutes |
| NFR-SEC-001 | Authentication | BCrypt cost ≥ 10; JWT key ≥ 256 bits from env; access 60 minutes, refresh 24 hours; role check on every endpoint; Table 72 permission tests 100% |
| NFR-SEC-002 | Secrets | LLM key, DB password, JWT key, ANON_KEY, INGEST_TOKEN only in `.env` (gitignored); never in the bundle, logs, exported files, artifacts, screenshots; gitleaks clean; searching `dist/` for keys = 0 |
| NFR-SEC-003 | Input | Size/type/domain checks per Table 7; parameterized queries; CSV-injection escaping; no HTML rendered from logs; bad input never executes or causes a 500 |
| NFR-REL-001 | Graceful degradation | ML/LLM down: every page still works with precomputed data, replay continues PRECOMPUTED, status icons shown; restart recovers automatically within ≤ 30 seconds (fault injection) |
| NFR-REL-002 | Idempotency | Artifact import (sha256), ingest (event_uid), status transitions (target state) |
| NFR-AVL-001 | One-command start | `docker compose up -d` on a clean machine; healthchecks for db, ml, api, web; ready within ≤ 10 minutes (with build) / ≤ 2 minutes (with images); MAN-SYS-004 |
| NFR-USB-001 | Usability | Overview → Critical details in ≤ 3 clicks; 3/3 testers within ≤ 60 seconds (MAN-SYS-002) |
| NFR-USB-002 | Accessibility | Contrast ≥ 4.5:1 (WCAG 2.1 AA) in both modes; severity not by colour alone; keyboard usable |
| NFR-MNT-001 | Model extensibility | Adding a model only needs files + a `model_registry.json` entry; the FE reads the list from the API (tested with a fake `lof`) |
| NFR-MNT-002 | Code quality | Structure `pipeline/`, `ml-service/`, `api/`, `web/`, `docs/`; linters ruff, Checkstyle/Spotless, ESLint; unit tests for metrics, ECDF, severity, state machines; `make check` green before G4 |
| NFR-PRT-001 | Portability | Linux, Windows (WSL2), macOS with Docker; linux/amd64 images, arm64 note; runs on ≥ 2 OSes |
| NFR-CMP-001 | Browsers | Chrome, Edge, Firefox (latest 2 versions), ≥ 1366×768 (MAN-SYS-003) |
| NFR-REP-001 | Reproducibility | `make reproduce` regenerates every table/figure; the manifest records commit, data SHA-256, library versions, config, seeds; classic models match to 4 digits, deep learning differs by ≤ 0.01 F1 |
| NFR-REP-002 | Evaluation integrity | 4/4 tests: no forbidden fields; calibration never reads test; disjoint splits; injection only in test |
| NFR-DAT-001 | Licensing | Repo and submissions contain no raw data; the datasheet records licenses + citations |
| NFR-DAT-002 | Number consistency | Dashboard = `metrics.json` (4 digits); `tools/check_dashboard_consistency.py` matches 100% of the Comparison page |
| NFR-OBS-001 | Logging | JSON logs (time, level, traceId, endpoint, latency, result code), no secrets/full prompts; `/actuator/health`, `/health`; trace an ingest through API and ML by traceId |

## 12. Business rules (Appendix G)

| ID | Rule |
|---|---|
| BR-01 | Only public data; never collect/generate raw logs ourselves |
| BR-02 | Never redistribute raw data; only scripts, aggregate statistics, the datasheet; identifiers anonymized |
| BR-03 | Labels, source metadata and technical identifiers are never features |
| BR-04 | Thresholds and ensemble weights chosen on validation only; T3 reuses T1's thresholds |
| BR-05 | Split by host (BETH) or time/time blocks (LMD); never random per-event splits |
| BR-06 | Injected events only in test; injected techniques not in train/val; always `label_source=injected` |
| BR-07 | Replay only the test data of the active artifact |
| BR-08 | Dashboard and report numbers come from the frozen, versioned artifact; never edited by hand |
| BR-09 | The LLM only explains, never decides labels; always shown with SHAP and the faithfulness badge |
| BR-10 | Three roles, permissions per Table 72, no self-registration |
| BR-11 | Each alert has exactly one state per the state machine; severity assigned at creation, unchanged when settings change |
| BR-12 | Every technique assigned to an event has a source (injection, original label, reviewed rule) and a confidence |
| BR-13 | Secrets only server-side; never in the browser, logs, files |
| BR-14 | Metrics/values that cannot be computed show N/A with a reason; never replaced by 0 |

## 13. Metric definitions and protocol (Appendix D)

Each metric stores value, OK/N/A status, numerator, denominator, run_id, seed, variant. 0 only when the denominator is valid and the numerator is 0. Never compare metrics directly across scenarios with different data.

| Metric | Formula | N/A when |
|---|---|---|
| Precision | TP/(TP+FP) | TP+FP = 0 |
| Recall | TP/(TP+FN) | no positives |
| F1 | 2PR/(P+R) | P or R is N/A |
| FPR / Specificity | FP/(FP+TN); 1 − FPR | no negatives |
| AUC-ROC | `roc_auc_score` | only one class |
| AUC-PR | `average_precision_score` | no positives |
| Precision@100 | positives in the top-100 / 100 | test < 100 events |
| Per-technique Recall | TPt/(TPt+FNt) with `attack_technique=t` | T3 only |
| Train/inference time | wall-clock seconds; inference on 1,000 samples, median of 5 runs; record the machine config | – |
| Adversarial AUC | mean 5-fold AUC injected/background | PASS ≤ 0.75 < WARN ≤ 0.90 < FAIL |
| Faithfulness | \|cited ∩ top-5\| / \|cited\| | 0 when cited is empty |
| Duplicate rate | test rows with `dup_in_train` / test rows | – |

Protocol: same benchmark, split, feature transforms, threshold policy and metric tooling; report each scenario before aggregating; every "better" claim comes with mean ± std over 3 seeds; differences smaller than the summed standard deviations → "equivalent"; never generalize to enterprise environments. Reference comparisons (MAN-EXP-003): best published BETH AUC 0.850 (Isolation Forest); LMD-2023 Extra Trees F1 99.41% under a different setup. "Too good" results (F1 ≥ 0.99 or AUC-ROC ≥ 0.999) must be investigated for leakage.

## 14. Use cases (Appendix C)

| UC | Name | Actor | FR |
|---|---|---|---|
| UC-01 | Log in and log out | ADMIN, ANALYST, VIEWER | AUT-001..003 |
| UC-02 | Manage accounts and settings | ADMIN | AUT-004, SET-001 |
| UC-03 | Build the benchmark | RESEARCHER | DAT-001..011 |
| UC-04 | Train and evaluate models | RESEARCHER | MDL-001..009, XAI-001..004 |
| UC-05 | Import an artifact into the system | ADMIN | ING-001, MDL-009 |
| UC-06 | Monitor the overview | ANALYST, VIEWER | OVR-001..003, HST-001, ING-006 |
| UC-07 | Investigate and triage alerts | ANALYST | ALT-001..003, XAI-001..004, HST-002 |
| UC-08 | Replay and attack injection | ANALYST | RPL-001..003, ING-003..006 |
| UC-09 | Send logs directly | Log Sender | ING-002..006 |
| UC-10 | Compare models | ANALYST, VIEWER | CMP-001..003 |
| UC-11 | View the ATT&CK heatmap | ANALYST, VIEWER | ATK-001..002, XAI-002 |
| UC-12 | Upload and analyse a file | ANALYST | UPL-001..003 |
| UC-13 | Export alerts to CSV | ANALYST | ALT-004 |
| UC-14 | Explore the benchmark | ANALYST, VIEWER | BEN-001..002, DAT-010..011 |

Main flows worth remembering: UC-05 check the contract → import in a transaction → set active → tell the ML Service to reload models. UC-07 open the alert → SHAP → "Explain" (cache or `/explain`) → change status + audit. UC-09 ingest → store → `/predict` (200 ms) → severity, grouping → `/topic/alerts` → 202.

## 15. Pending decisions (Appendix F)

Do not run official experiments with configurations that depend on unclosed TBDs. The actual status is recorded in `PRODUCT_STATUS.md`.

| ID | Decision | Impact | Due | MAN step |
|---|---|---|---|---|
| TBD-01 | Use LMD-2023 or switch to ATLASv2 (single-host) | FR-DAT-002 | 18:00 25/11/2026 | MAN-DATA-002, 003 |
| TBD-02 | LLM provider + model, actual quota (default free Gemini tier; Groq/OpenRouter fallback) | FR-XAI-003 | 12:00 26/11/2026 | MAN-ACC-003 |
| TBD-03 | 4–6 T3 techniques (proposed T1003.001, T1059.001, T1053.005, T1218.011, T1047; exclude those in LMD: T1210, T1550.002, T1550.003) | FR-DAT-003, 009, FR-ATK-002 | 22:00 26/11/2026 | MAN-REV-003 |
| TBD-04 | Cover-page information | Cover, footer | Before submission | MAN-DOC-001 |
| TBD-05 | Final severity boundaries (default 0.25/0.5/0.75; target Critical ~5–15% of alerts) | FR-ING-005, FR-SET-001 | 22:00 28/11/2026 | MAN-EXP-005 |
| TBD-06 | Use BETH's `sus` label as a weak label for supervised T2 models, or keep N/A | FR-MDL-002, 003 | After Demo 1 | MAN-ADV-002 |
| TBD-07 | Instructor direction (Linux or Windows, LLM investment, report format) | Everything | After Demo 1 | MAN-ADV-002, 003 |

## 16. Acceptance and change management (Appendix I)

Accepted when: (1) 100% of High FRs; (2) ≥ 80% of Medium FRs (≥ 16/20); (3) all of NFR-SEC, NFR-REP-002, NFR-DAT-001, NFR-DAT-002, NFR-REL-001, NFR-AVL-001 met; (4) every TBD closed or its impact clearly recorded; (5) gates G0–G5 passed. Evidence: test IDs/demo scripts, configuration, input data, observed results, Pass/Fail/Blocked, person and date; Docker, Java, Python, Node versions, browser, active run_id, LLM, `.env` (no values).

Change management after the 24/11/2026 baseline (I.3): (1) record it (affected IDs, cause, proposer); (2) impact analysis via the traceability matrix; (3) team-lead approval (and the instructor's if scope changes), frozen results are never overwritten – experiment changes create a new run_id; (4) update the docs + one Version history line. Requirement IDs stay stable; dropped requirements are marked "Cancelled", IDs never reused.

## 17. Planning – schedule, gates, roles, manual steps

**Schedule**: D1–D7 = 25/11–01/12/2026 (Vietnam time). Meetings at 9:00 and 21:00. Work more than half a day late → fallback plan.

| Day | Main technical work |
|---|---|
| D1 (Wed 25/11) | BETH ETL; Python environment, IForest/RF on BETH; Spring Boot skeleton, Flyway, Docker Compose; React skeleton, layout, mocks |
| D2 (Thu 26/11) | LMD ETL, split, dedup; 4 classic models on both tracks, artifact v0; import job, `/overview`, `/alerts`; Overview and Alerts pages with the real API |
| D3 (Fri 27/11) | T3 injection, adversarial validation; DeepLog, LSTM (Colab), 3 seeds; `/models`, `/metrics`, `/curves`, `/events`, `/hosts`; Comparison page, details drawer |
| D4 (Sat 28/11) | Datasheet; ensemble, ablation, SHAP, ATT&CK; ML Service `/predict` `/explain`, ingest, fallback; ATT&CK heatmap, Hosts, Benchmark |
| D5 (Sun 29/11) | LLM top-50, freeze; replay, attack injection, upload, JWT; Replay, Upload, Login pages, explanation panel |
| D6 (Mon 30/11) | Integration, bug fixing, polish; write the report |
| D7 (Tue 01/12) | Slides, README, rehearsal, submission |

**Quality gates**:

| Gate | Time | Criteria |
|---|---|---|
| G0 | D1 12:00 | Private repo + branch protection + correct `.gitignore`; `.env` on 4 machines, `docker compose config` error-free; `openapi.yaml` signed, mock server running |
| G1 | D1 18:00 | BETH, LMD-2023 (or the ATLASv2 decision), EVTX on the machines; TBD-01 in writing; `CHECKSUMS.txt`, `data_sources.md` |
| G2 | D2 22:00 | Benchmark v0 passed MAN-REV-001, 006; 4 classic models with T1/T2 results, artifact v0 importable; Overview, Alerts, short details working on real data; instructor demo scheduled; experiment config fixed |
| G3 | D5 22:00 | Every High FR of DAT, MDL, XAI, ING, RPL met; leakage verdict signed; ATT&CK reviewed; T3 fixed; results sanity-checked; demo LLM output checked; tag `results-v1`; dashboard matches `metrics.json` 100% |
| G4 | D6 22:00 | Every High FR; ≥ 80% Medium FRs; UX, browsers, clean machine passed; secrets sweep 0 findings; backup video |
| G5 | D7 | Complete cover; report numbers reviewed; 2 rehearsals; submission files open correctly |

**Roles**: TL team lead (closes TBDs, guards gates, works with the instructor, freezes, submits); M1 data (download, ETL, schema, split, injection, leakage, datasheet); M2 machine learning (features, 6 models, ensemble, metrics, SHAP, ATT&CK, LLM, ML Service); M3 backend/DevOps (Spring Boot, PostgreSQL, WebSocket, replay, upload, Docker Compose, security); M4 frontend/docs (React 11 pages, screenshots, video, slides). A team of 3: drop the Low requirement.

**Automation vs manual principle**: anything repetitive, rule-based and machine-verifiable → a script (NFR-REP-001). Five reasons a human is required: L1 legal/licensing; L2 identity and secrets; L3 expert judgement and academic responsibility; L4 person-to-person interaction; L5 final verification in the real environment.

**41 manual steps** (short names; details in Planning chapter 4):

| Group | Steps |
|---|---|
| ACC | 001 create the repo + permissions + `.gitignore`; 002 Kaggle token; 003 LLM key + close TBD-02 (`docs/llm_quota.md`, need 150 calls + 100 spare); 004 create/distribute `.env`, record `docs/secrets_owner.md`; 005 install Docker (WSL2 `memory=8GB`); 006 Colab GPU |
| DATA | 001 download BETH; 002 LMD-2023 + close TBD-01; 003 ATLASv2 (conditional); 004 clone EVTX-ATTACK-SAMPLES, `configs/evtx_inventory.csv`; 005 `data/raw/CHECKSUMS.txt` + `docs/data_sources.md`; 006 share raw data internally |
| REV | 001 review the schema mapping (20 records/source, `docs/reviews/schema_review.md`); 002 review the ATT&CK mapping (`reviewed_by`, `reviewed_at`, `configs/attack_catalog.json`); 003 fix T3 (TBD-03, `configs/bench.yaml`); 004 random label check (`label_review.md`); 005 leakage decision (`leakage_decision.md`); 006 approve the split |
| EXP | 001 freeze the config (`exp: freeze config v1`, ≤ 30 minutes/seed); 002 monitor sequence training (≥ 2/3 seeds); 003 sanity-check results (`results_sanity.md`); 004 review LLM output (`llm_review.md`, > 30% wrong → fix the prompt); 005 fix the severity boundaries (TBD-05); 006 freeze (`make reproduce`, tag `results-v1`, bugs after freezing → `results-v2`, never overwrite); 007 choose the demo scenario (`docs/demo_script.md`) |
| SYS | 001 sign the API/artifact contracts (`docs/openapi.yaml`, `docs/contracts_signoff.md`, Prism mock); 002 UX with 3 people (`ux_review.md`); 003 3 browsers × 2 resolutions; 004 clean-machine run; 005 secrets sweep (gitleaks, `git ls-files`, `web/dist/`); 006 cross-review `split`, `calibrate`, `ensemble`, `evaluate`, `SecurityConfig`, `AlertStateMachine`, `ReplayService` |
| ADV | 001 schedule the instructor demo; 002 present + minutes (TBD-06, 07); 003 update the SRS per feedback; 004 confirm submission requirements (`docs/submission.md`) |
| DOC | 001 cover (TBD-04); 002 report (numbers from `results-v1`, run_id stated); 003 screenshots of the 11 pages (`docs/screenshots/`); 004 backup video; 005 rehearsal; 006 submission |

**Main risks**: R1 LMD-2023 cannot be downloaded; R2 LLM quota exhausted during the demo (precompute top-50, cache, spare key); R3 injected data is recognizable (filter to the Sysmon channel, align time, MAN-REV-005); R4 sequence models not ready in time (30 minutes/seed, 1 seed, drop from the ensemble); R5 "too good" results; R6 late FE–BE–ML integration (contracts signed on D1, mocks, FE reads static JSON if needed); R7 leaked keys/data; R8 system failure during the demo (precomputed scores, a second machine, video); R9 the instructor changes direction; R10 absent team members. When a manual step is blocked: report it immediately, more than half a day → fallback plan, update Appendix F if requirements change, record in `docs/decisions.md`.
