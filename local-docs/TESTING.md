# Testing strategy – EndpointAD Lab

Sources: SRS (acceptance criteria per FR, chapter 6, Appendices D, E, I), Planning Appendix B. Detailed test-writing rules: `.claude/clean-code-skill/references/05-testing-workflow.md`.

## 1. Principles

- An FR is accepted when the **main flow, exceptions, permissions and post-operation data** meet the acceptance criteria (Appendix I.1). Acceptance criteria = the first mandatory automated test.
- SRS verification method: most FRs "Test"; FR-SET-002 "Demo"; NFRs per the table in §5.
- Tests are written together with code; no real raw data in tests (synthetic fixtures); no real Kaggle/LLM calls.
- Test Case ID: `TC-<FR>-NN` (e.g. `TC-ING-005-01`). SRS Appendix E says "Not designed yet" – the "Test" column below is filled in as tests are written (with the test file path).
- Experimental results (model metrics) are **output data**, not evidence of functional acceptance.

## 2. Test layers and tools

| Component | Tools | Run |
|---|---|---|
| pipeline, tools | pytest, numpy.testing, pytest-cov | `pytest pipeline tools` |
| ml-service | pytest, FastAPI TestClient | `pytest ml-service` |
| api | JUnit 5, AssertJ, spring-security-test, Testcontainers `postgres:16`, WireMock/MockWebServer for ML | `./mvnw verify` |
| web | Vitest, React Testing Library, MSW; Playwright (recommended) | `npm run test` |
| System | k6/JMeter, `ml-service/bench_predict.py`, Docker fault injection, `check_dashboard_consistency.py` | At milestones, before G4 |
| Combined | `make check` (lint + all tests + 4 integrity tests) | Before reporting done; green before G4 |

## 3. Mandatory integrity tests (NFR-REP-002 – 4/4 green)

| Test | Asserts | BR |
|---|---|---|
| `test_no_forbidden_features` | The feature list contains no label, label_source, source_dataset, event_uid, EventRecordID, ProcessId, ProcessGuid, host_id, … (Section 4.6) | BR-03 |
| `test_calibrate_does_not_read_test` | τ and ensemble weights do not change when test data changes; the function only receives validation | BR-04 |
| `test_split_disjoint` | train/val/test time ranges do not overlap (LMD, chronological policy); BETH test hosts are not in train; no window mixes splits | BR-05 |
| `test_injected_only_in_test` | `label_source=injected` only in test; injected techniques do not appear in train/val | BR-06 |

## 4. Test matrix per FR (condensed acceptance criteria)

| FR | Priority | Main assertion (Then…) | Test |
|---|---|---|---|
| AUT-001 | H | Correct login → `/auth/me` works; wrong → no session, generic message; 5th failure within 10 minutes → `AUTH_LOCKED` for 5 minutes | |
| AUT-002 | H | After logout the old token gets 401; expired access → `AUTH_TOKEN_EXPIRED`; repeated logout is idempotent; UI goes to `/login` on 401 | |
| AUT-003 | H | VIEWER `PATCH /alerts/{id}/status` → 403; ANALYST `POST /admin/users` → 403; INGEST only `POST /ingest`; 403 is audited; Table 72 matrix 100% | |
| AUT-004 | M | New account logs in with the assigned role; locked account cannot log in; each operation 1 audit; duplicate name `INPUT_INVALID`; locking/deleting the last ADMIN `ACCESS_DENIED`; 3 seed accounts when the DB is empty | |
| DAT-001 | H | Rows read = rows per file; `evil` distribution per split printed; no row changes split; missing file/column → error code | |
| DAT-002 | H | Event counts per class match the published ones ±1% or are explained in the datasheet; label mapping Normal→0, EoRS/EoHT→1; `label_class` kept | |
| DAT-003 | H | Every record has `attack_technique`; no Security channel left; list of skipped files printed | |
| DAT-004 | H | Drop rate ≤ 0.5% per source or explained; `event_uid` unique; 2 runs give the same file hashes | |
| DAT-005 | M | No original host/user names left; same input + key → same value; missing `ANON_KEY` → `CONFIG_INVALID` | |
| DAT-006 | H | No window contains events from two splits; every event in ≥ 1 window; host < 50 events → `is_short` + `<PAD>` | |
| DAT-007 | H | train/val/test times do not overlap (LMD); BETH test hosts not in train; the report states the policy; < 1% positives → time_blocks (→ interleaved_blocks if enabled); `SPLIT_INFEASIBLE` | |
| DAT-008 | H | Duplicate rate reported; results have full and dedup variants | |
| DAT-009 | H | No injected event in train/val; every injected event has a technique; same seed same T3; seen technique → `INJECTION_TECHNIQUE_SEEN` | |
| DAT-010 | H | Verdict by threshold (≤ 0.75 PASS; ≤ 0.90 WARN; > 0.90 FAIL); the Benchmark dashboard shows it correctly | |
| DAT-011 | M | Every number in the datasheet generated automatically; missing report → "N/A" | |
| MDL-001 | H | Feature list written to the manifest; no forbidden fields (automated test); fit on train only | |
| MDL-002 | H | Each model has an artifact + training time; RF/XGB T2 = N/A `NO_POSITIVE_IN_TRAIN` shown on the dashboard | |
| MDL-003 | H | DeepLog window score = share of keys outside top-g; event score = causal score from past keys; > 30 minutes → `TIMEOUT` | |
| MDL-004 | H | Calibration never reads test (review + test); manifest records P1/P2; ECDF 1,001 points; T3 uses T1's τ | |
| MDL-005 | H | Weights + τens saved; recomputed ensemble scores error < 1e-6; N/A models excluded; all w = 0 → uniform | |
| MDL-006 | H | Every metric recomputed from `predictions.parquet` by `verify_metrics.py` with error < 1e-6; zero denominator → N/A | |
| MDL-007 | H | The comparison table shows mean ± std and `n_seeds`; a failed seed → aggregate over the rest | |
| MDL-008 | M | The ablation table has all variants (each model, uniform ensemble, optimal, leave-one-out) for T1 and T3 | |
| MDL-009 | H | `validate_artifact.py` PASS; the ML Service starts with only the artifact folder; missing file → `ARTIFACT_INCOMPLETE` | |
| XAI-001 | H | Sum of SHAP + base = model output, error < 1e-3 (sample of 100); Vietnamese feature names; none → `explanation_status=N/A` | |
| XAI-002 | H | Injected events always carry the HIGH technique from the table; every technique has a MITRE link; lsass rule (Event ID 10) → T1003.001 LOW; ≤ 3 candidates | |
| XAI-003 | M | Top-50 shown without network calls; ≤ 10 new calls/minute/user; key never in the browser; error/timeout 20 seconds → error code + SHAP still shown; invalid schema not stored | |
| XAI-004 | M | Faithfulness badge shown; < 0.6 → warning label; empty citations → 0; the report has the mean/distribution over the top-50 | |
| ING-001 | H | After import, the Comparison page = `metrics.json`; re-import does not duplicate (`IMPORT_DUPLICATE`); wrong version 422; failure midway rolls back, keeps the old active one | |
| ING-002 | H | 500 valid events → 202 `accepted=500`; resending does not duplicate; > 500/2 MiB → 413; wrong schema → `rejected[]`; wrong token 401 | |
| ING-003 | H | Online scores of tabular models = precomputed scores, error < 1e-6; sequence models only take part with a full buffer; `MODEL_NOT_AVAILABLE` | |
| ING-004 | H | Stopping ml during replay → alerts continue `PRECOMPUTED`; restart → `ONLINE` ≤ 30 seconds; no score → `UNSCORED`, retried once after 5 seconds | |
| ING-005 | H | Same host 30 seconds apart → 1 alert; 90 seconds → 2; severity matches the default formula; raised to at least HIGH by tactic; UNSCORED creates no alert | |
| ING-006 | H | New alert appears on Overview and Alerts within ≤ 2 seconds (p95); `/topic/events` ≤ 4 times/second; reconnect backoff | |
| RPL-001 | H | 100× ≥ 100 events/second; Pause ≤ 1 second; Seek 50% to the right position; wrong command `REPLAY_INVALID_STATE`; limit 1/user, 2/system | |
| RPL-002 | H | Injecting T1003.001 at 10× → alert with the technique within ≤ 5 seconds if detected, otherwise "missed"; `injected_live`; track L → `REPLAY_INJECT_UNSUPPORTED` | |
| RPL-003 | H | 100% of replayed event_uids belong to the test split; requesting another split → `REPLAY_SOURCE_FORBIDDEN` | |
| OVR-001 | H | Card values match direct DB counts; Precision/Recall match the `metrics.json` ensemble; N/A has an explanation | |
| OVR-002 | H | Brushing a range → KPIs and top-N update; ≤ 500 buckets | |
| OVR-003 | M | Clicking technique T1003.001 → Alerts filtered by that technique | |
| ALT-001 | H | Filter "Critical + T1003.001" returns only alerts matching both; 1 million events meets NFR-PERF-001; filters in the URL; an invalid filter keeps the previous one | |
| ALT-002 | H | Overview → Critical details in ≤ 3 clicks; every element shown or N/A with a reason; `NOT_FOUND` | |
| ALT-003 | M | NEW→ACK→RESOLVED succeeds; RESOLVED→NEW rejected; each transition 1 audit; FALSE_POSITIVE needs a note; VIEWER 403 | |
| ALT-004 | M | Row count = alerts matching the filter; opens with correct Vietnamese in Excel (BOM); escapes `=+-@`; > 100,000 → `EXPORT_TOO_LARGE` | |
| HST-001 | M | Risk score = round(100 × max ensemble); clicking a host opens its timeline | |
| HST-002 | M | Every anomalous event in the range appears on the chart even when sampled (≤ 5,000 points) | |
| CMP-001 | H | Every cell matches `metrics.json` to 4 digits; N/A with a reason; states P1/P2 | |
| CMP-002 | H | AUC in the legend matches `metrics.json`; hiding a model removes its curve | |
| CMP-003 | M | At threshold = τ (rounded to the grid) the values match the CMP-002 matrix | |
| ATK-001 | M | Clicking the T1059.001 cell → Alerts filtered, row count = count in the cell; empty with explanation | |
| ATK-002 | M | Per-technique recall matches the `per_technique` key of `metrics.json`; green/yellow/red at the right thresholds; leakage flag | |
| UPL-001 | M | `samples/upload_valid.csv` accepted; missing `ts` column rejected naming the column; > 50 MiB/200,000 rows → 413; > 20% errors → REJECTED | |
| UPL-002 | M | 200,000 rows ≤ 5 minutes; progress at least every 2 seconds; ML fails 3 times → FAILED, already scored data kept | |
| UPL-003 | M | After deletion, querying events of the job scenario = 0 rows; deleting a RUNNING job → `JOB_INVALID_STATE`; auto-deleted after 7 days | |
| BEN-001 | M | Numbers match `bench_stats.json`; missing → N/A | |
| BEN-002 | M | Verdict and AUC match `leakage_report.json` | |
| SET-001 | M | Setting b3 = 0.6 → a new alert with m = 0.65 is Critical; old alerts unchanged; constraint violation `INPUT_INVALID`; audited | |
| SET-002 | L | (Demo) Reload keeps the choice; contrast meets NFR-USB-002 in both modes | |

## 5. NFR verification

| NFR | Method | Measurement / criterion |
|---|---|---|
| PERF-001 | Load test k6/JMeter | DB ≤ 3 million events, 5 concurrent users; p95 ≤ 1.5 seconds for `/overview`, `/timeline`, `/alerts` (50), `/metrics` |
| PERF-002 | `ml-service/bench_predict.py` | Batch of 50 events p95 ≤ 200 ms |
| PERF-003 | Demo + log measurement | 100×, 10 minutes, ≥ 100 events/second, no lost events, UI ≥ 30 fps |
| PERF-004 | Test | 200,000 rows ≤ 5 minutes |
| SEC-001 | Test | BCrypt ≥ 10; JWT key ≥ 256 bits from env; no business endpoint reachable without a token; permission matrix 100% |
| SEC-002 | Inspection + scanning tools | gitleaks 0 findings; searching for keys in `web/dist/` = 0 |
| SEC-003 | Test | Malicious inputs (SQL, HTML/script, `=` cells) are not executed, no 500 |
| REL-001 | Fault injection | Stop ml: no page errors; restart recovers within ≤ 30 seconds |
| REL-002 | Test | Artifact import, ingest and status changes sent twice create no duplicates |
| AVL-001 | Demo (MAN-SYS-004) | Clean machine: `docker compose up -d` ready within ≤ 10 minutes (with build) / ≤ 2 minutes |
| USB-001 | Usability (MAN-SYS-002) | 3/3 people outside the UI team: Overview → Critical + understand why in ≤ 60 seconds, ≤ 3 clicks |
| USB-002 | Inspection | Contrast ≥ 4.5:1 in both modes; severity not conveyed by colour alone; keyboard support |
| MNT-001 | Test | Adding a fake model `lof` to the registry → it appears on the Comparison page without FE changes |
| MNT-002 | Inspection | Folder structure, linters, unit tests for metrics/ECDF/severity/state machines; `make check` green |
| PRT-001 | Demo | Runs on ≥ 2 operating systems of team members |
| CMP-001 | Test (MAN-SYS-003) | 11 pages × Chrome/Edge/Firefox × 1366×768 and 1920×1080, no blocking errors |
| REP-001 | Analysis | `make reproduce` on another machine: classic models match to 4 digits, deep learning differs by ≤ 0.01 F1 |
| REP-002 | Test | 4/4 integrity tests (§3) |
| DAT-001 | Inspection | `git ls-files` has no raw data; the datasheet records licenses and citations |
| DAT-002 | Test | `tools/check_dashboard_consistency.py` matches 100% of Comparison page cells |
| OBS-001 | Inspection | JSON logs with traceId; trace one ingest through api and ml |

## 6. Acceptance conditions (Appendix I)

- 100% of High FRs (37), ≥ 80% of Medium FRs (≥ 16/20).
- Met: all NFR-SEC, NFR-REP-002, NFR-DAT-001, NFR-DAT-002, NFR-REL-001, NFR-AVL-001.
- Every TBD closed or its impact clearly recorded; gates G0–G5 passed.
- Evidence per item: test ID/demo script, configuration, input data, observed result (screenshot/log/measurement file), Pass/Fail/Blocked, person and date. Record the environment: Docker, Java, Python, Node versions, browser, active `run_id`, LLM, `.env` (no values).
- Detailed checklist: Planning Appendix B (used at G3/G4).

## 7. Test data

- Small synthetic fixtures that mimic the BETH/LMD/EVTX columns (never copies of real data) in each component's `tests/fixtures/`.
- A synthetic mini-artifact following DR-03, shared by the api, ml-service and web MSW tests; created by a single script/fixture.
- `samples/upload_valid.csv`: a valid illustrative CSV per DR-02 (synthetic data).
