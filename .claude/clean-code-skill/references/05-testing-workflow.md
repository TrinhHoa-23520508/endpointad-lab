# 05. Test-alongside workflow and verification

## Principle

Every piece of new code ships with tests in the same change: failing test (red) → minimal code (green) → refactor. When a test cannot be written first (exploring a library, a Colab notebook), write it right after the exploration step, before moving on. Never leave tests for the end.

The acceptance criterion of each FR (Given – When – Then) is the **first mandatory** test. The full list per FR is in `local-docs/TESTING.md`. Test Case IDs follow `TC-<FR>-NN` (e.g. `TC-ING-005-01`); the SRS says "Not designed yet" for this column, so update the matrix in `local-docs/TESTING.md` when writing tests.

## Test pyramid per component

| Component | Layer | Tools | Notes |
|---|---|---|---|
| pipeline | Unit tests of pure functions (ECDF, metrics, ensemble, window, split, dedup, inject, anonymize) | pytest, numpy.testing | The majority; small synthetic data |
| pipeline | Integrity tests (NFR-REP-002) | pytest | 4 mandatory tests, run in `make check` |
| pipeline | End-to-end CLI steps on a mini fixture | pytest + `tmp_path` | Check error codes, old results never overwritten |
| ml-service | Unit: scorer, sequence buffer, LLM (fake provider) | pytest | Never call a real LLM in tests |
| ml-service | API | FastAPI `TestClient`/httpx | Load a synthetic mini artifact |
| ml-service | Parity online = precomputed (error < 1e-6) | pytest | FR-ING-003 |
| api | Domain unit tests (severity, alert grouping, state machines, CSV escaping) | JUnit 5, AssertJ | `@ParameterizedTest` |
| api | Web/security slices | `@WebMvcTest` + spring-security-test | Table 72 permission matrix |
| api | DB integration | `@SpringBootTest` + Testcontainers `postgres:16` | Never mock repositories |
| api | ML Service integration | WireMock/MockWebServer faking a slow/failing `/predict` | FR-ING-004 |
| web | Components/hooks | Vitest + React Testing Library + MSW | Loading/empty/error states, N/A |
| web | E2E demo flow (recommended) | Playwright | Overview → Critical details in ≤ 3 clicks |
| system | Performance | k6 or JMeter; `ml-service/bench_predict.py` | NFR-PERF-001/002, at milestones |
| system | Fault injection | `docker compose stop ml` during replay | NFR-REL-001 |

## Minimum per new behaviour

1. One happy-path test (the acceptance criterion).
2. One boundary-value test (exactly at the threshold: 500 events, 2 MiB, 30 positives, AUC 0.75/0.90, 60-second grouping window, 20% bad rows...).
3. One error/invalid-input test checking the exact **SRS error code** and HTTP status.
4. Time logic: control `Clock`/time parameters, no `sleep`.
5. Operations that must be idempotent (artifact import, ingest, status changes, logout): send twice, the result equals sending once.
6. Random logic: same seed gives the same result.

## Mandatory tests per component (from the SRS)

### Evaluation integrity (NFR-REP-002 – 4/4 must be green)

- `test_no_forbidden_features`: the feature list does not contain `label`, `label_source`, `source_dataset`, `event_uid`, `EventRecordID`, `ProcessId`, `ProcessGuid`, `host_id` or the identifiers in section 4.6.
- `test_calibrate_does_not_read_test`: calibrate/ensemble functions only receive validation data (checked through the signature + a "poisoned" test fixture that does not change τ).
- `test_split_disjoint`: train/val/test time ranges do not overlap (LMD, chronological); BETH test hosts are not in train; no window mixes two splits.
- `test_injected_only_in_test`: events with `label_source=injected` only in test; injected techniques do not appear in train/val.

### Data and model pipeline

- Windows 50/25 per host, `is_short` + `<PAD>` when < 50 events; every event in ≥ 1 window.
- Split: chronological 60/20/20; switch to `time_blocks` (10 blocks, 6/2/2) when a split has < 1% positives; optional `interleaved_blocks`; `SPLIT_INFEASIBLE`.
- Normalize: unique `event_uid`; two runs give the same file hash; rows missing required fields are dropped and counted in `rejected_rows`.
- Anonymization: same key same value; missing `ANON_KEY` → `CONFIG_INVALID`.
- ECDF: 1,001 quantile points; P1 when validation has ≥ 30 positives (max F1), otherwise P2 (99th percentile).
- Ensemble: grid w ∈ {0, 0.25, 0.5, 0.75, 1}, normalized to sum 1; P2 → uniform weights; all weights 0 → uniform; recomputed scores error < 1e-6.
- Online seed selection (`online_seed: auto`): chosen on validation only; tie → 42.
- DeepLog: window score = share of actual keys outside the top-g (g = 9); causal per-event scoring.
- Metrics: match the Appendix D definitions; N/A (not 0) when the denominator is 0; `tools/verify_metrics.py` recomputes from `predictions.parquet` with error < 1e-6.
- SHAP: sum of contributions + base value = model output, error < 1e-3 on a sample of 100 events.
- Artifact: `tools/validate_artifact.py` PASS; missing files → `ARTIFACT_INCOMPLETE`, no archive created.

### Business API

- Authentication: correct login can call `/auth/me`; wrong login opens no session and does not reveal which field was wrong; 5th failure within 10 minutes → `AUTH_LOCKED` for 5 minutes; expired token → 401 `AUTH_TOKEN_EXPIRED`; repeated logout is idempotent.
- Permission matrix: one parameterized test (role × endpoint → 2xx/401/403); VIEWER `PATCH /alerts/{id}/status` = 403; ANALYST `POST /admin/users` = 403; the INGEST token only works for `POST /ingest`. 403 is audited.
- Ingest: 500 valid events → 202 `accepted=500`; batch > 500 or > 2 MiB → 413 `PAYLOAD_TOO_LARGE`; events with a wrong schema go to `rejected[]` with their index; resending the same batch creates no duplicates; `ts` more than 24 hours in the future is rejected.
- Scoring: ML slower than 200 ms or failing → `PRECOMPUTED`; no precomputed score → `UNSCORED`, retried exactly once after 5 seconds; ML back up → `ONLINE` within 30 seconds.
- Alerts: two anomalies on the same host 30 seconds apart → one alert; 90 seconds → two; severity matches the formula with the default config; escalation to at least HIGH by tactic; `UNSCORED` creates no alert; changing settings does not change the severity of existing alerts (BR-11).
- State machines Alert/UploadJob/ReplaySession: cover every edge; every command from a terminal state is rejected with the right code.
- Artifact import: idempotent by SHA-256 (`IMPORT_DUPLICATE` 409), wrong version → 422, failure midway rolls back and keeps the old artifact active.
- Replay: only the test split (100% of replayed event_uids belong to test); 1 running session per user, 2 per system; injection into track L → `REPLAY_INJECT_UNSUPPORTED`.
- Upload: valid files accepted; a missing `ts` column is rejected naming the column; > 20% bad rows → REJECTED; deleting a job → 0 events in the job's scenario; deleting a RUNNING job → `JOB_INVALID_STATE`.
- CSV: rows = alerts; UTF-8 with BOM; cells starting with `=`,`+`,`-`,`@` get a `'` prefix; > 100,000 rows → `EXPORT_TOO_LARGE`.
- Input security: SQL strings, HTML/script, `=` cells never execute or cause a 500 (NFR-SEC-003).

### Web

- Every page: loading, empty (with guidance) and error states; N/A values shown with an explanation.
- Severity shown with both colour and text; filters reflected in the URL; `alertId` in the URL reopens the drawer.
- Model list comes from the API (adding a fake `lof` model to the registry shows up without code changes – NFR-MNT-001).
- WebSocket disconnect: backoff 1–2–4–8 seconds (max 30) and reload via REST.
- Never render HTML from log data.

## Test data

- **Never** use or commit raw BETH/LMD/EVTX data in tests. Use small synthetic fixtures (a few dozen events) generated in code or small hand-made files in `tests/fixtures/` mimicking the source columns.
- A synthetic mini-artifact (following DR-03) shared by the api, ml-service and web (MSW) tests.
- Test data builders: `anEvent().onHost("h_0000abcd").at(ts).build()`, `anAlert().withStatus(NEW).build()`.

## Testcontainers (api)

```java
@TestConfiguration(proxyBeanMethods = false)
public class PostgresContainerConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>(DockerImageName.parse("postgres:16-alpine"));
    }
}
```

The image must match the version in `docker-compose.yml` (PostgreSQL 16). One shared container config for all tests.

## Test-writing conventions

- Names describe behaviour (see file 04). Three blocks separated by blank lines.
- One concept per test; multiple assertions only when they describe one outcome.
- No order dependence, no shared state, no `sleep` (use a fake `Clock`, Awaitility for async).
- Do not mock value types or the thing under test. Mock/fake at external boundaries: LLM provider, ML Service (when testing api), Kaggle/GitHub (never called in tests).
- Compare floats with an explicit tolerance (`pytest.approx(abs=1e-6)`, `isCloseTo(x, within(1e-6))`).

## Coverage (skill guidance – the SRS sets no threshold)

- Measure: JaCoCo (api), pytest-cov (pipeline, ml-service), Vitest coverage (web).
- Suggested targets for new code: pure business functions (metrics, ECDF, ensemble, severity, alert grouping, state machines, authorization) ≥ 90% branches; application/service layer ≥ 80% lines; each component overall ≥ 60% lines.
- Coverage is an indicator, not a goal: tests must make meaningful assertions. Never exclude logic from measurement to get a number; never lower thresholds to pass.

## `make check` (NFR-MNT-002 – must be green before gate G4)

At minimum: `ruff check` + `ruff format --check` + `pytest` (pipeline, ml-service, including the 4 integrity tests) → `./mvnw verify` (tests, JaCoCo) → `npm run lint && npm run test` (web). Windows: `scripts\ead.ps1 check`.

## Verification tools

| Script | Purpose | Requirement |
|---|---|---|
| `tools/verify_metrics.py` | Recompute metrics independently from `predictions.parquet`, error < 1e-6 | FR-MDL-006 |
| `tools/validate_artifact.py` | Check existence, schema, cross-consistency of the artifact | FR-MDL-009 |
| `tools/model_report.py` | Model comparison table + best model per scenario + "too good" warning | FR-MDL-007 |
| `tools/check_dashboard_consistency.py` (planned) | Match 100% of Comparison page cells with `metrics.json` (4 digits) | NFR-DAT-002 |
| `ml-service/bench_predict.py` | `/predict` p95 for batch 50 ≤ 200 ms | NFR-PERF-002 |
| `tools/make_figures.py` | ROC/PR figures from `curves/` | Section 4.9 |

## When you are stuck and cannot write a test

Usually a design signal: move time/randomness into parameters, separate computation from I/O, reduce dependencies, split classes. Never drop the test.
