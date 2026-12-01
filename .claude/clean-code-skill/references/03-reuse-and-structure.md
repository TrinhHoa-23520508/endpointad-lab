# 03. Reuse and structure

If the repo already has code laid out differently from below, **follow the existing layout** and record the difference in `local-docs/PRODUCT_STATUS.md`. The top-level folders are mandatory (MAN-ACC-001, NFR-MNT-002); the inner structure is the skill's suggested convention.

## Repository layout

```
endpointad-lab/
├── pipeline/                 Python 3.12 – the pipeline package (offline CLI)
│   ├── data/                 FR-DAT-*: ingest, normalize, split, dedup, inject, leakage, datasheet
│   ├── models/               FR-MDL-*: features, detectors, calibrate, ensemble, select, evaluate, export, runtime
│   ├── xai/                  FR-XAI-*: shap, attack mapping, llm (shared with ml-service through the package)
│   └── notebooks/            EndpointAD_full_pipeline.ipynb, train_sequence.ipynb (Colab, MAN-ACC-006)
├── ml-service/               FastAPI: /predict /explain /models /reload /health (internal)
├── api/                      Spring Boot 3, Java 21, Maven, Flyway
├── web/                      React 18 + TS + Vite + Tailwind + ECharts
├── tools/                    log_sender.py, verify_metrics.py, validate_artifact.py, make_figures.py, model_report.py
├── scripts/                  ead.ps1, fetch_datasets.py, import_artifact.py
├── configs/                  bench.yaml, exp.yaml, exp.demo.yaml, schema/*.json, evtx_technique_map.csv, attack_rules.yaml
├── docs/                     contracts/, team/
├── data/                     (gitignored) raw/<source>/, processed/; raw/CHECKSUMS.txt may be committed
├── artifacts/                (gitignored) <run_id>/
├── docker-compose.yml        db, ml, api, web with healthchecks (NFR-AVL-001)
├── .env.example              environment variable template (no real values)
└── Makefile                  make check, make reproduce
```

## `api` layout (by feature)

```
com.endpointad.api
├── auth          FR-AUT-001..003: login/logout/refresh/me, JWT, SecurityConfig, login lockout
├── user          FR-AUT-004: account management, seeding 3 accounts from .env
├── artifact      FR-ING-001: ArtifactImport, reading /artifacts, activating versions
├── event         Event, Prediction, /events/{uid}, /events/{uid}/context
├── ingest        FR-ING-002: POST /api/v1/ingest, X-Ingest-Token
├── scoring       FR-ING-003/004: MlClient, precomputed scores, UNSCORED retry, PendingEventSweeper
├── alert         FR-ING-005, FR-ALT-001..004: alert grouping, severity, status, CSV
├── alertengine   pure alert grouping/severity logic
├── explanation   FR-XAI-001..004 API side: stored SHAP, LLM requests, 10 calls/minute/user limit
├── replay        FR-RPL-001..003: ReplaySession, attack library, inject
├── upload        FR-UPL-001..003: UploadJob, worker, 7-day clean-up
├── analytics     FR-OVR, FR-HST, FR-CMP, FR-ATK, FR-BEN: read queries for the dashboard
├── settings      FR-SET-001
├── audit         AuditLog (section 4.10)
├── realtime      STOMP config, throttled publisher
└── common        Problem Details, error codes, Clock config, traceId filter, CSV escaping
```

Each package splits into `web` (controller, DTO) → `application` (service, transactions) → `domain` (entity, enum, pure rules) → `infrastructure` (repository, HTTP client) where useful. `domain` never imports Spring Web. Controllers are thin: input validation (Bean Validation) and a service call.

## `ml-service` and `web` layout

- `ml-service/app/`: `main.py` (startup, loads the artifact on start), routes (predict, explain, models, reload, health), scoring wrapper around `pipeline.models.runtime.TrackScorer`, LLM providers, settings (Pydantic Settings reading env).
- `web/src/`: `pages/` (11 pages), `components/` (shared: SeverityBadge, NaValue, ScoreSourceBadge, EmptyState, ErrorState...), feature folders (hooks + components per feature), `api/` (REST client + STOMP client), `lib/` (time and number formatting).

## Reuse decision

Before writing something new, in order:

1. Look in the current component for a function/class doing similar work.
2. Look in `common` (api), the shared package (Python), `components/` and `lib/` (web).
3. Look in already declared libraries (scikit-learn, PyOD, pandas, Spring, ECharts) before writing your own.
4. Only when all three come up empty, write something new.

Almost but not quite matching: extend it if the change is small and tested; if you would have to bend its meaning, create a new one with a different name.

## Rule of three

- First time: write it directly. Second time: accept the duplication. Third time: extract a shared function/class with its own tests and replace all three places.
- Exception: duplicated **business knowledge** (formulas, thresholds, forbidden lists) must be consolidated from the second occurrence.

## One place for each piece of knowledge

| Knowledge (SRS source) | Single place |
|---|---|
| Fields forbidden as features (BR-03, section 4.6) | `pipeline/schema.py` (`FORBIDDEN_FEATURE_FIELDS`) + test |
| `event_uid` = SHA-256(`source_dataset|source_file|row_or_record_id`) | One function in the pipeline; the API has an equivalent for LIVE/UPLOAD with a cross-check test |
| HMAC-SHA-256 anonymization `h_`/`u_` + 8 hex (FR-DAT-005) | `pipeline/data/anonymize.py` |
| ECDF with 1,001 quantiles + P1/P2 τ selection (FR-MDL-004) | `pipeline/models/calibrate.py`; the ML Service reads the exported `ecdf.json`, never recomputes |
| Ensemble formula and weight renormalization when models are missing (FR-MDL-005, FR-ING-003) | Pure functions shared by pipeline/ML Service (`pipeline.models.runtime`) |
| Metric definitions (Appendix D) | `pipeline/models/metrics.py`; `tools/verify_metrics.py` implements them independently for cross-checking |
| Margin m, severity, escalation by tactic (FR-ING-005) | The alert engine's severity classifier |
| Grouping alerts on the same host within the grouping window (FR-ING-005, FR-SET-001) | The alert engine's grouper |
| State transition tables (section 3.16) | The matching enum |
| Permission matrix (Table 72) | `SecurityConfig` + a single parameterized test |
| Error codes and HTTP statuses (section 3.18) | `common/ErrorCode` enum + one `@RestControllerAdvice` |
| CSV injection escaping (`=`,`+`,`-`,`@` → prefix `'`) | One CSV cell escaper in `common` |
| Faithfulness = \|cited ∩ top5\| / \|cited\| (FR-XAI-004) | One function in the LLM module |
| Severity colour + text, N/A display | `web/src/components/SeverityBadge.tsx`, `NaValue.tsx` |
| SRS thresholds/limits (batch 500, 2 MiB, 50 MiB, 200,000 rows, 100,000 export rows, 10 LLM calls/minute...) | Named constants or `@ConfigurationProperties` / Pydantic Settings; default user settings in a Flyway migration |

## Cross-component contracts (never change on your own)

| Contract | Canonical file | Used by |
|---|---|---|
| DR-01 `endpoint_event` | `docs/contracts/ARTIFACT_CONTRACT.md` §5 + `pipeline/schema.py` | pipeline, ingest, upload, DB |
| DR-02 CSV upload | `local-docs/FRONTEND_BACKEND_MAPPING.md` §3 | api, web |
| DR-03 artifact v1.0 | `docs/contracts/ARTIFACT_CONTRACT.md` + `tools/validate_artifact.py` | pipeline, api, ml-service |
| REST + STOMP | `docs/contracts/API_CONTRACT.md` (later `docs/openapi.yaml`, signed in MAN-SYS-001) | api, web |
| Internal ML Service | `docs/contracts/ML_SERVICE_CONTRACT.md` | api, ml-service |

A contract change = a requirement change → Appendix I.3; update the schema, validator, tests and `local-docs/FRONTEND_BACKEND_MAPPING.md` in the same change.

## Pure functions separated from I/O

- Formulas (metrics, ECDF, ensemble, severity, alert grouping, faithfulness, host risk score = `round(100 × max ensemble)`) are pure functions: clear inputs, clear outputs, no clock, file or DB access.
- Orchestrators read data, call pure functions, write results. The hardest parts are tested with example tables, without Spring/FastAPI.

## DTOs and mapping

- Each endpoint has its own request/response records. Do not share DTOs between endpoints just because they look alike today.
- Entity ↔ DTO mapping is hand-written in small tested mappers (or MapStruct if the team agrees).
- The frontend types follow the API contract; do not re-declare response types inconsistently.

## Config and constants

- No magic numbers. Secrets are read only from env (see the `.env.example` template in `local-docs/SETUP.md`).
- Experiment config in `configs/exp.yaml`, `configs/bench.yaml`; after MAN-EXP-001 ("exp: freeze config v1") every change must state a reason.
