# Product status – EndpointAD Lab

> Living file. **Every AI session/team member updates it at the end of the session**: FR table, decisions, risks, next steps, session log. Never delete log history; add new rows at the top.

- Last updated: **2026-12-10** (full-pipeline notebook rewritten and tested end to end locally on real LMD-2023 + EVTX; dashboard consistency checker; ATT&CK URL fix)
- Requirements version: SRS v1.1 (11/12/2026, aligned with the code; LaTeX source in `local-docs/EndpointAD_Docs_LaTeX/srs`, PDF `local-docs/SRS_EndpointAD_Lab.pdf`), Planning v1.0
- Active artifact (`run_id`): `20261201-0617-demo000` (**synthetic data**, `synthetic: true`, regenerated 01/12 after the float32 feature change) – SHA-256 `566612685072e174fc07945c7d1ea2faf6e52d0955e45ec84e34d57871cd622f`
- Results tag: none yet (`results-v1` is created by the team lead in MAN-EXP-006, only after running on real data)

## 1. Repository state

Git: GitHub `TrinhHoa-23520508/endpointad-lab` branch `main` (first commit 01/12, public). All 4 components + tooling:

| Component | Folder | State | Checks |
|---|---|---|---|
| Data pipeline | `pipeline/data`, `pipeline/common`, `configs/bench.yaml`, `configs/attack_rules.yaml` (12 draft rules, `approved: false`), `configs/evtx_technique_map.csv` (draft, real paths), `scripts/fetch_datasets.py` | Done; **build on real LMD-2023 + real EVTX works (90 s)**; real BETH not tried yet (needs a Kaggle token) | 33 + 10 tests green |
| Model pipeline | `pipeline/models` (+ `select.py` online_seed auto), `pipeline/xai`, `pipeline/demo.py`, `configs/exp*.yaml`, `tools/validate_artifact.py`, `verify_metrics.py`, `make_figures.py`, `model_report.py`, `pipeline/notebooks/EndpointAD_full_pipeline.ipynb` (fully automated), `train_sequence.ipynb` | Done; run on 1/5 of real LMD PASS validate/verify | 36 tests green; demo artifact regenerated 01/12 |
| ML Service | `ml-service/` (FastAPI, Python 3.12) | Done | 38 tests green; image builds + healthy |
| API | `api/` (Spring Boot 3.4, Java 21) | Done | `mvn verify` 117+ tests green (incl. Testcontainers) |
| Web | `web/` (React 18 + TS + Vite) | 11 pages done | build/lint/69 tests green; image builds |
| Infrastructure | `docker-compose.yml`, `.env.example`, `scripts/ead.ps1`, `Makefile`, `tools/log_sender.py`, `scripts/import_artifact.py` | Done | `docker compose up` → 4 services healthy |

Contracts between components: `docs/contracts/*.md` + `api/src/main/resources/db/migration/V1..V3`. Coordination decisions: `docs/team/COORDINATION.md`.

**End-to-end tested on the Docker stack (30/11, re-checked 01/12)**: login → import demo artifact (4.9 s; 32,341 events, 217 alerts, 118 explanations) → every dashboard endpoint 200 → LIVE ingest via `log_sender.py` (scored ONLINE, alerts created) → T1 replay at 100× ONLINE (~100 events/s) → inject T1003.001 → "injected" HIGH alert → CSV export → CSV upload (300/300 ONLINE) → ML fault drill. 01/12: new demo artifact imported with `scripts/import_artifact.py`, ML UP, live events scored.

## 2. FR status

Legend: ⬜ not started · 🟨 in progress / not fully verified · ✅ done (green tests) · ⛔ blocked · ➖ cancelled.

| FR | Priority | Status | Test | Notes |
|---|---|---|---|---|
| FR-AUT-001 Login | H | ✅ | CoreApiIntegrationTest, web tests | Lock after 5 failures/10 minutes |
| FR-AUT-002 Logout/session expiry | H | ✅ | CoreApiIntegrationTest | Rotating refresh, HttpOnly cookie |
| FR-AUT-003 Authorization | H | ✅ | CoreApiIntegrationTest (401/403 matrix + audit) | |
| FR-AUT-004 Account management | M | ✅ | CoreApiIntegrationTest | |
| FR-DAT-001 BETH | H | 🟨 | pipeline/tests/data | Fixtures + stand-in only; needs MAN-DATA-001 (Kaggle token) |
| FR-DAT-002 LMD-2023 | H | 🟨 | pipeline/tests/data, test_real_data_formats | **Real file loaded 01/12** (1,752,836 rows, counts match); awaiting TBD-01 sign-off |
| FR-DAT-003 EVTX | H | 🟨 | pipeline/tests/data | **Real repo read 01/12** (5 techniques, 90 events); mapping still a draft awaiting MAN-REV |
| FR-DAT-004 Normalization | H | ✅ | test_data_units | |
| FR-DAT-005 Anonymization | M | ✅ | test_data_units | Needs the real `ANON_KEY` |
| FR-DAT-006 Windows | H | 🟨 | pipeline/tests/models | Windows built inside pipeline.models (causal sequences ≤ 50 keys/host) |
| FR-DAT-007 Split | H | ✅ | test_split_disjoint, test_real_data_formats | Real LMD needs `interleaved_blocks` (§9 #11) |
| FR-DAT-008 Dedup | H | ✅ | test_data_units | Column `dup_in_train` |
| FR-DAT-009 T3 injection | H | ✅ | test_injected_only_in_test | Technique list awaiting TBD-03 |
| FR-DAT-010 Leakage | H | ✅ | test_data_build | Synth WARN; real data FAIL (0.996); MAN-REV-005 review |
| FR-DAT-011 Datasheet | M | ✅ | test_data_build | |
| FR-MDL-001 Features | H | ✅ | test_no_forbidden_features | float32 |
| FR-MDL-002 Classic | H | ✅ | pipeline/tests/models | iforest W weak on synth (AUC≈0.61) |
| FR-MDL-003 Sequence | H | ✅ | pipeline/tests/models | CPU; Colab notebook ready |
| FR-MDL-004 ECDF + threshold | H | ✅ | test_calibrate_does_not_read_test | Rounded to 9 decimals |
| FR-MDL-005 Ensemble | H | ✅ | ensemble recompute < 1e-6 | |
| FR-MDL-006 Metrics | H | ✅ | verify_metrics | |
| FR-MDL-007 Multiple seeds | H | ✅ | test_select_seed | 13/42/2026; online seed auto by validation |
| FR-MDL-008 Ablation | M | ✅ | | |
| FR-MDL-009 Artifact | H | ✅ | validate_artifact 16/16 | |
| FR-XAI-001 SHAP | H | ✅ | additivity in manifest.xai | |
| FR-XAI-002 ATT&CK | H | ✅ | | LOW rules use the draft (deviation recorded in the manifest) |
| FR-XAI-003 LLM | M | 🟨 | ml-service tests (mock) | No real key yet (MAN-ACC-003, TBD-02); demo uses `template` explanations |
| FR-XAI-004 Faithfulness | M | ✅ | ml-service + api tests | |
| FR-ING-001 Artifact import | H | ✅ | CoreApiIntegrationTest + stack | 4.9 s; `scripts/import_artifact.py` |
| FR-ING-002 Ingest | H | ✅ | RealtimeFlowIntegrationTest + stack | Oversized batch → 413 `PAYLOAD_TOO_LARGE` |
| FR-ING-003 Scoring | H | ✅ | parity test | p95 177 ms @100 events |
| FR-ING-004 Fallback | H | ✅ | MlClientTimeoutTest, EventScoringPipelineTest + stack drill | ml stopped during replay → PRECOMPUTED; restarted → ONLINE; `PendingEventSweeper` 30 s |
| FR-ING-005 Severity + grouping | H | ✅ | SeverityAndGroupingTest | Default boundaries (TBD-05) |
| FR-ING-006 Real time | H | ✅ | realtime tests | p95 ≤ 2 s not measured yet |
| FR-RPL-001 Replay session | H | ✅ | ReplayState tests + stack | |
| FR-RPL-002 Attack injection | H | ✅ | stack (T1003.001 detected) | |
| FR-RPL-003 Source restriction | H | ✅ | | |
| FR-OVR-001 KPIs | H | ✅ | stack | Includes precision/recall |
| FR-OVR-002 Timeline | H | ✅ | stack | |
| FR-OVR-003 Distribution/top-N | M | ✅ | stack | |
| FR-ALT-001 List | H | ✅ | CoreApiIntegrationTest | |
| FR-ALT-002 Details | H | ✅ | CoreApiIntegrationTest | |
| FR-ALT-003 Triage | M | ✅ | AlertRulesTest | |
| FR-ALT-004 CSV export | M | ✅ | AlertRulesTest + stack | |
| FR-HST-001 Host list | M | ✅ | stack | `riskScore` 0–1; SRS wants ×100 → the web multiplies |
| FR-HST-002 Host timeline | M | ✅ | stack | |
| FR-CMP-001 Metric table | H | ✅ | stack | |
| FR-CMP-002 ROC/PR/CM | H | ✅ | stack | |
| FR-CMP-003 Threshold slider | M | ✅ | stack | |
| FR-ATK-001 Count heatmap | M | ✅ | stack | |
| FR-ATK-002 Detected/Missed | M | ✅ | stack | |
| FR-UPL-001 Upload | M | ✅ | upload tests + stack | |
| FR-UPL-002 Async analysis | M | ✅ | stack (300/300 ONLINE) | Upload batches use `ML_BATCH_TIMEOUT_MS` (10 s) |
| FR-UPL-003 View/clean up | M | ✅ | RealtimeFlowIntegrationTest | |
| FR-BEN-001 Statistics | M | ✅ | stack | |
| FR-BEN-002 Datasheet/leakage | M | ✅ | stack | |
| FR-SET-001 Severity thresholds | M | ✅ | CoreApiIntegrationTest | |
| FR-SET-002 Light/dark | L | 🟨 | | Theme toggle exists; not checked in a browser |

Total (preliminary): High 33/37 ✅ (4 🟨: DAT-001..003 need real-data sign-off, DAT-006) · Medium 19/20 ✅ (XAI-003 awaiting an LLM key) · Low 0/1.

## 3. NFR status

| NFR | Status | Evidence |
|---|---|---|
| NFR-PERF-001..004 | 🟨 | Artifact import 4.9 s; dashboard endpoints < 50 ms; `/predict` p95 177 ms @100 (API chunks ≤ 100) |
| NFR-SEC-001..003 | 🟨 | JWT HS256, BCrypt, keys never reach the browser (web dist checked); gitleaks not run yet |
| NFR-REL-001 | ✅ | Drill 30/11: `docker compose stop ml` during 100× replay → dashboard 200, `/system/status` ml DOWN, alerts PRECOMPUTED; `start ml` → LIVE scored ONLINE |
| NFR-REL-002 | ⬜ | |
| NFR-AVL-001 | ✅ | `docker compose up -d --build` → 4 services healthy |
| NFR-USB-001..002 | 🟨 | Partly checked in Chrome (Overview, Alerts, Models, ATT&CK) |
| NFR-MNT-001..002 | 🟨 | |
| NFR-PRT-001, NFR-CMP-001 | 🟨 | Windows 11 + Docker Desktop works |
| NFR-REP-001 | 🟨 | Demo reproducible in ~3–6 minutes; full real-data run not done yet |
| NFR-REP-002 | ✅ | 4 integrity tests green |
| NFR-DAT-001..002 | 🟨 | `tools/check_dashboard_consistency.py`: 360/360 Model comparison cells = metrics.json (10/12, quick-test artifact); NFR-DAT-001 needs the final gitleaks/`git ls-files` sweep |
| NFR-OBS-001 | ✅ | traceId on every request, `/actuator/health` |

## 4. TBD decisions

Only recorded when there is a written decision from the team lead. AI never closes them.

| ID | Status | Decision | Date / person | Source |
|---|---|---|---|---|
| TBD-01 LMD-2023 or ATLASv2 | Not recorded | Code works with the real LMD-2023 (01/12) | | |
| TBD-02 LLM provider/model | Not recorded | Code supports gemini/groq/openrouter | | |
| TBD-03 T3 techniques | Not recorded | Real-data draft: T1003.001, T1218.011, T1547.001, T1112, T1047; synth uses T1003.001, T1059.001, T1547.001, T1218.011, T1021.002, T1112 | | |
| TBD-04 Cover page | Not recorded | | | |
| TBD-05 Severity boundaries | Not recorded | Default 0.25/0.5/0.75 | | |
| TBD-06 `sus` label for T2 | Not recorded | Default: keep N/A | | |
| TBD-07 Instructor direction | Not recorded | | | |

## 5. Quality gates and manual steps

| Gate | Due | Status | Notes |
|---|---|---|---|
| G0–G2 | 25–26/11 | Late | Met with the MVP on 30/11 |
| G3 Feature + results freeze | 29/11 | Features met 30/11; **no real results yet** | Needs the full real-data run |
| G4 Code freeze | 30/11 22:00 | Not yet | |
| G5 Submission | 01/12 | Not yet | |

Remaining MAN steps (humans): MAN-DATA-001..005 (download data + licenses, `local-docs/DATA_GUIDE.md`), MAN-ACC-003/004 (LLM key, real `.env` values – `.env` is currently a copy of `.env.example`), MAN-REV-* (review `configs/attack_rules.yaml`, `evtx_technique_map.csv`, leakage verdict, split policy), MAN-EXP-006 (tag `results-v1`), close the TBDs.

## 6. How to run

- MVP: `scripts\ead.ps1 setup` → `scripts\ead.ps1 demo-artifact` (≈3–6 minutes, or use an existing artifact) → `scripts\ead.ps1 up` → http://localhost:8080 → admin → Admin → Import artifact (or `scripts\ead.ps1 import artifacts\<run_id>`).
- Real data (team members): `local-docs/TEAM_SETUP_TRAINING_GUIDE.md` – Colab notebook `pipeline/notebooks/EndpointAD_full_pipeline.ipynb` (enter secrets only) or `scripts\ead.ps1 fetch-data → build-data → train → report <run_id> → import <file>`. Details: `DATA_GUIDE.md`, `TRAINING_GUIDE.md`.

## 7. Next steps

1. Humans: run the notebook on **Kaggle** overnight (TEAM_SETUP_TRAINING_GUIDE §2a: Internet on, BETH added as input, `ANON_KEY` secret, Save & Run All) – free Colab (12.7 GB) ran out of memory in training; on Colab the real data build worked (BETH 763,144/188,967/188,967). Then import the artifact locally; set the real `.env`; review the ATT&CK rules + `evtx_technique_map.csv`. Open: Colab benchmark report showed `split_disjoint` FAIL "L: 1 host in several splits" – check which BETH host (snippet given to the user).
2. Team lead reviews §9 #11 (`interleaved_blocks` split) and the "too good" T1 results (§8) before writing the report.
3. The notebook ran end to end in a simulated Kaggle environment on 12/11 (platform `kaggle`, separate Python 3.12 env via uv, BETH from `/kaggle/input`, profile `quick` and the full→fast time fallback; real LMD/EVTX download + checks; training on a 1/6 LMD benchmark because the dev machine had ~3 GB free RAM). Not yet run on real Kaggle.
4. (Optional) Save RF with `n_jobs=1` and regenerate artifacts (`/predict` RF 39 → 22 ms).
5. Browser check of the remaining pages: Replay/Upload/Admin via the UI, light theme (the `/attack?mode=coverage` bug is fixed).

## 8. Risks / open issues

| Risk | Level | Handling |
|---|---|---|
| `/predict` batch of 500 ≈ 411 ms | Low | OMP/MKL limited to 2 threads (p95 177 ms @100) and the API chunks ≤ 100; PRECOMPUTED fallback remains |
| Results so far are on synthetic data | High | The report must use real data; "SYNTHETIC DEMO DATA" banner |
| T1 on real LMD-2023 "too good" (AUC-PR ≈ 1.0 for deeplog/lstm_sup/ensemble, run on 1/5 of the data) | High | LMD attacks come in contiguous bursts + different timing from the background; `model_report.py` warns. Must be analysed (dedup, remove time features) and stated in the report |
| `adversarial_auc` FAIL (0.996) between injected EVTX events and the LMD background | High | Differences in empty fields (user) and timing between the two sources; "0" placeholders already removed; the rest awaits MAN-REV-005 |
| Full LMD-2023 needs ≥ ~20 GB RAM to train | Medium | Colab High-RAM; or the `fast` profile; features already float32 |
| The LMD author's Drive limits downloads | Low | The notebook keeps `LMD-2023.rar` in Drive `endpoint_data/raw_cache` after the first download |

## 9. Change proposals / SRS deviations (awaiting the team lead per Appendix I.3)

| # | Issue | Proposal / applied in the MVP | Status |
|---|---|---|---|
| 1 | LIVE `event_uid` undefined | sha256("live\|host\|ts\|event_code\|process\|cmd"); if the client sends 64 hex it is used as is (API_CONTRACT §0) | Applied, awaiting sign-off |
| 2 | Ports 8080/8081 | web 8080, api 8081, ml 8000 internal | Applied, awaiting sign-off |
| 3 | snake_case vs camelCase | DTOs camelCase; `endpoint_event` snake_case | Applied, awaiting sign-off |
| 4 | Python 3.11 (SRS) | ml image + dev use 3.12 because xgboost 3.4.1/shap 0.54.1 need ≥ 3.12 and pickles must match versions | Applied, awaiting sign-off |
| 5 | T3 contains the T1 test set → duplicate `event_uid` on import | A uid repeated in a later scenario is stored as sha256(scenario\|uid) | Applied |
| 6 | Sequence score = max over windows | Changed to causal (≤ 50 previous keys on the same host) so online = precomputed | Applied, awaiting sign-off |
| 7 | Oversized ingest batch: SRS "INPUT_INVALID 413" | Returns `PAYLOAD_TOO_LARGE` 413 | Applied, awaiting sign-off |
| 8 | Upload batches of 5,000 rows | 500 rows/batch (`/predict` limit) | Applied |
| 9 | LOW ATT&CK rules must be reviewed | Demo enables `include_draft_rules` (recorded in manifest.deviations); real runs disable it | Applied for the demo |
| 10 | Leakage: string-length features | log2 buckets, process_name length dropped (exact lengths → FAIL AUC 0.92) | Awaiting MAN-REV-005 |
| 11 | FR-DAT-007 time split is infeasible for the real LMD-2023 (all attacks in the last 2 days) | 3rd fallback `interleaved_blocks` (100 blocks, 6/2/2 interleaved; enabled in `configs/bench.yaml`, disable with `split_fallback: none`) | Applied, **awaiting MAN-REV-006** |
| 12 | Fixed `online_seed` 42 (SRS) | `online_seed: auto` in `exp.yaml`: seed chosen by ensemble validation AUC-PR (never test); the demo keeps 42 | Applied, awaiting sign-off |
| 13 | float64 feature matrix | float32 (trees already use float32; PCA scored in float64 per chunk) so the full LMD fits in RAM | Applied |

## 10. Technical decisions (outside the SRS)

| Date | Decision | Reason |
|---|---|---|
| 29/11 | The API reads Parquet with DuckDB JDBC → CSV → PostgreSQL COPY | Fast (4.9 s), no Hadoop needed |
| 29/11 | The API uses JdbcTemplate, no JPA entities | Two parallel agents only depend on the SQL schema |
| 29/11 | ml-service wraps `pipeline.models.runtime.TrackScorer` | Online = offline scores exactly |
| 29/11 | Web: React Query, react-router, @stomp/stompjs, ECharts, mock layer `npm run dev:mock` | Parallel development without the API |
| 30/11 | Replay: events are not copied; replay alerts are new rows + `alert_event` table | Never touches immutable artifact data |
| 01/12 | Shared data/artifacts via Google Drive `endpoint_data/` (raw_cache, processed, artifacts); code via GitHub | Data must not be committed (BR-02); the Drive connector is limited to 10 MB, so the notebook writes to Drive itself |
| 01/12 | Documentation in English; no AI co-author trailers in commits | User request |

## 11. Session log (newest first)

| Date | Who | Done | FR | Open |
|---|---|---|---|---|
| 2026-12-11 | Claude Code | Kaggle support for the notebook (platform detection, uv Python 3.12 env, BETH from input, Kaggle secrets, outputs in /kaggle/working, 12 h time budget with full→fast fallback, OOM fallback, MPLBACKEND=Agg for subprocesses); lower memory: LMD read/mapped in chunks (identical parquet output, peak ~0.65 GB for the read), PCA fit without extra copy, per-seed candidates spilled to disk; `fetch_datasets --beth-dir`; validator tolerance at τ fixed (contract unchanged); notebook builder in repo; branch `kaggle-support` | MDL-003, DAT-001 | Real Kaggle run; merge branch to main |
| 2026-12-11 | Claude Code | SRS v1.1: LaTeX updated to match the code (version table of 13 changes, DAT/MDL/ING/UPL rows, artifact contract, interfaces + new TikZ deployment diagram, quality tools), recompiled (165 pages); notebook `DATA_ONLY` mode + dataset submission package (tested); MiKTeX updated to fix fancyvrb/kernel mismatch | DAT-001..011, MDL-003/007/009, ING-002..004, UPL-002 | Team-lead approval of v1.1 items marked "awaiting review"; full Colab run |
| 2026-12-10 | Claude Code | Rewrote `pipeline/notebooks/EndpointAD_full_pipeline.ipynb` (Colab + local; profiles auto/full/fast/quick; raw-data verification; benchmark cache; best-seed training; export + checks; save/download; apply to the running dashboard); `tools/check_dashboard_consistency.py` (NFR-DAT-002) + `tools/sample_processed.py` + tests; experiment-config `notes` → manifest.deviations; ATT&CK `?mode=` URL fix + test. Headless notebook run: 6 min, download 46 s, build 87 s, training 2.7 min, validate/verify PASS, import + 360/360 consistency PASS; demo artifact re-activated afterwards | MDL-009, ING-001, ATK-002, NFR-DAT-002 | Full Colab run with real BETH; team-lead reviews (§9 #11–13) |
| 2026-12-01 | Claude Code | Removed AI co-author trailers from history (force-push), added the rule to CLAUDE.md/CODING_RULES; architecture diagram in README; translated all published docs and the notebook text to English | – | – |
| 2026-12-01 | Claude Code | Checked real data: LMD-2023 (author's Drive) + real EVTX; fixed loaders (numeric labels, time column, "0" placeholders), added the `interleaved_blocks` split, fixed `evtx_technique_map.csv`; `online_seed: auto`; float32 features; `scripts/fetch_datasets.py`, `scripts/import_artifact.py`, `tools/model_report.py`, automated Colab notebook, `TEAM_SETUP_TRAINING_GUIDE.md`; full LMD build 90 s, 1/5-data run 5.6 minutes PASS; regenerated the demo artifact; commit + push to GitHub | DAT-002, DAT-003, DAT-007, MDL-007/009 | Full notebook run on Colab; real BETH; review §9 #11–13; "too good" results |
| 2026-11-30 | Claude Code (lead + 6 agents) | Contracts, api skeleton, compose; 6 agents built pipeline-data, pipeline-models, ml-service, api-core, api-realtime, web; demo artifact; ran the Docker stack and tested end to end | Most FRs (see §2) | 2 realtime bugs, `/predict` latency, browser check, real data, commit |
| 2026-11-29 | Claude Code | Read SRS + Planning; rewrote the `.claude/clean-code-skill` skill; created the `local-docs/*.md` set | – | – |
