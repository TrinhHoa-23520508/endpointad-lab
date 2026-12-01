---
name: endpointad-clean-code
description: Rules for writing clean, architecturally correct, SRS-compliant and always-tested code for the EndpointAD Lab project (Python ML pipeline, FastAPI ML Service, Java 21 + Spring Boot 3 + PostgreSQL 16 business API, React 18 + TypeScript + Vite + shadcn/ui + ECharts dashboard, Docker Compose). Use whenever writing, changing, refactoring or reviewing code, or planning the implementation of an FR/NFR/BR of the project.
---

# EndpointAD Lab Clean Code Skill

This skill applies to every code change in the project. Read this whole file first; open a file in `references/` only when you touch the matching topic. The full product context is in `local-docs/` (start with `local-docs/README.md`).

## Sources of truth (in priority order)

1. `local-docs/SRS_EndpointAD_Lab.pdf` (SRS v1.0, baseline 24/11/2026) is the **single source of truth**. Every code element must be traceable to at least one FR/NFR/BR/DR ID.
2. `local-docs/Planning_EndpointAD_Lab (1).pdf`: 7-day schedule, gates G0–G5, 41 manual steps `MAN-XXX-NNN`.
3. `local-docs/SRS_DIGEST.md`: structured summary of both PDFs (read this first; open the PDF only when the exact wording is needed).
4. `local-docs/PRODUCT_STATUS.md`: current state, closed TBD decisions, next steps.

When code differs from the SRS: fix the code to match the SRS, **or** propose a change per Appendix I.3 (record it in the "Change proposals" section of `PRODUCT_STATUS.md`). AI never approves requirement changes itself, never silently changes data contracts, and never overwrites frozen results.

## Project context (no need to ask again)

- Product: an anomaly-detection system for endpoint logs, running locally with Docker Compose. "Precompute – serve later" model: the offline pipeline exports an immutable artifact `artifacts/<run_id>/` (contract DR-03, version 1.0) → the API imports it into the DB → the ML Service scores new events → the dashboard displays them.
- Four code components: `pipeline/` (Python CLI: `pipeline.data`, `pipeline.models`), `ml-service/` (FastAPI: `/predict`, `/explain`, `/models`, `/reload`, `/health`, only inside the Docker network), `api/` (Spring Boot 3, Java 21, Spring Security JWT, JdbcTemplate, STOMP/WebSocket, Flyway), `web/` (React 18 + TS + Vite + Tailwind + ECharts, 11 pages). Plus `tools/`, `scripts/`, `configs/`, `docs/`.
- Data: BETH (Linux, track L, scenario T2), LMD-2023 (Windows Sysmon, track W, T1; ATLASv2 fallback per TBD-01), EVTX-ATTACK-SAMPLES (injected into test → T3). Common schema `endpoint_event` (DR-01).
- Models: `iforest`, `pca`, `rf`, `xgb`, `deeplog`, `lstm_sup` + `ensemble`; 3 seeds {13, 42, 2026}; ECDF-normalized scores on validation; threshold policies P1/P2.
- Roles: ADMIN, ANALYST, VIEWER + an INGEST token. No self-registration.
- What needs the most careful testing: evaluation integrity (BR-03..06), ECDF normalization and threshold selection, ensemble, metrics, severity and alert grouping, state machines, authorization, scoring fallback, idempotency.

## Boundary: what AI must NOT do on behalf of humans

`MAN-*` steps (Planning) need identity, licenses or academic responsibility. AI may only prepare scripts, templates and drafts; it does **not**: accept dataset terms, create accounts/API keys, generate or write real secret values into files, sign off (`reviewed_by`, `contracts_signoff.md`, `leakage_decision.md`...), close TBDs, create the `results-v1` tag, edit experimental numbers, or submit the project. If work is blocked by an unfinished MAN step: name the step ID, do the unblocked part (e.g. with synthetic fixtures), and record it in `PRODUCT_STATUS.md`.

AI also never adds `Co-Authored-By` trailers (or any AI attribution) to commits or PRs.

## Mandatory workflow for every change

1. **Locate the requirement**: find the related FR/NFR/BR/DR/UC ID in `SRS_DIGEST.md`; read the mandatory statement, exceptions, acceptance criteria (Given – When – Then). Check dependent TBD/MAN items in `PRODUCT_STATUS.md`.
2. **Read existing code** of the relevant component and look for things to reuse (see `references/03-reuse-and-structure.md`).
3. **Write tests first or alongside**: the FR acceptance criterion is the first test (see `references/05-testing-workflow.md`). No test = not done.
4. **Write the minimal code to pass**, in the right component, package and layer.
5. **Refactor** once green: rename, extract functions, remove duplication, use patterns only under real pressure.
6. **Run checks**: the component's tests, linters (ruff / Spotless+Checkstyle / ESLint), `make check` if available; for pipeline changes also run the integrity tests and `tools/verify_metrics.py`/`tools/validate_artifact.py` when relevant.
7. **Self-review** with `references/08-review-checklist.md`.
8. **Update documentation** (in English): `local-docs/PRODUCT_STATUS.md` (FR status, next steps, risks), and `FRONTEND_BACKEND_MAPPING.md` / `TESTING.md` / `RUNBOOK.md` / `SETUP.md` if contracts, commands or run instructions change.

Definition of "done": code + tests + the step-6 checks + the step-8 doc updates in one change. The final report states: FR IDs delivered (fully or partly), tests added, run results, open items.

## Core rules (summary)

| Topic | Rule |
|---|---|
| Naming | Use exact SRS terms: `Event`/`endpoint_event`, `Prediction`, `Alert`, `ModelRegistry`, `ArtifactImport`, `ReplaySession`, `UploadJob`, `AttackCandidate`, `Explanation`, `MetricResult`, `Curve`, `Setting`, `AuditLog`; `track` (W/L), `scenario` (T1/T2/T3/LIVE/UPLOAD-<jobId>), `tau`, `scoreNorm`, `margin`, `severity`, `scoreSource`. No invented synonyms. Units in names (`timeoutMs`, `groupingWindowSeconds`). |
| Functions | One thing, short (< 20 lines target), ≤ 3 parameters (more → group into a record/dataclass), no boolean flag branching, early return. |
| Classes/modules | One responsibility; composition over inheritance; inject via constructor (Java), parameters/Depends (FastAPI), props/hooks (React). |
| Business constants | No magic numbers. Every SRS threshold (200 ms, 500 events, 2 MiB, 60-second grouping, 0.25/0.5/0.75, ...) is a named constant or typed config, defined in one place. |
| Errors | Use the exact SRS section 3.18 error codes; the API returns Problem Details `{code,status,message,details,traceId}` from a single `@RestControllerAdvice`; the pipeline stops with an error code and never overwrites old results. Never swallow errors. |
| N/A | A value that cannot be computed is N/A with a reason (`NO_POSITIVE_IN_TRAIN`, `TIMEOUT`, `UNSCORED`...), never replaced by 0 (BR-14). Use `Optional`/`None`/deliberate union types. |
| Comments | None by default. Keep only "why" comments; requirement references are allowed (`BR-04`). See `references/04-comments-policy.md`. |
| Tests | Each new behaviour: happy path + edges + errors; FR acceptance criteria become tests. Time via `Clock`/parameters, randomness via seeds. |
| Scope | Do exactly the assigned FR; no features outside the SRS (H.4 Out of scope), no premature optimization. High before Medium, Low last. |

## Inviolable rules (violation = wrong results or a wrong demo)

| ID | Rule | How the code keeps it |
|---|---|---|
| BR-03 | Labels, source metadata and technical identifiers are never features | Forbidden list in one place; the features step stops with `FEATURE_FORBIDDEN`; automated test |
| BR-04 | Thresholds and ensemble weights are chosen on validation only; T3 reuses T1's τ | calibrate/ensemble functions only accept validation arrays in their signatures; a test proves test data is not read |
| BR-05 | Split by host (BETH) or by time/time blocks (LMD); never random | Test `test_split_disjoint` |
| BR-06 | Injected events only in test; injected techniques not in train/val; `label_source=injected` | `INJECTION_TECHNIQUE_SEEN`; test |
| BR-07 | Replay only `split=test` data of the active artifact | `REPLAY_SOURCE_FORBIDDEN`; test that 100% of replayed events belong to test |
| BR-08 | Dashboard/report numbers come from the frozen artifact; no manual edits | No endpoint/UI edits metrics; `check_dashboard_consistency.py` |
| BR-09 | The LLM only explains, never decides labels; always shown with SHAP and the faithfulness badge | The scoring flow never depends on the LLM |
| BR-13 / NFR-SEC-002 | Secrets only in the server-side `.env`; never in the browser, logs, exported files, artifacts | No secrets read in `web/`; structured logs never contain tokens/full prompts |
| BR-02 / NFR-DAT-001 | Never commit or publish raw data | `.gitignore` blocks `data/`, `artifacts/`, `*.parquet`, `*.evtx`, `*.joblib`, `*.pt`, `.env`; test fixtures are synthetic |

## Never do

- No comments that restate the code, no dead code, no banners, no history comments.
- No business logic in controllers, entity getters/setters, React components or scattered SQL.
- Never let the ML Service access the DB or publish a port to the host; never let the frontend call the ML Service or the LLM directly.
- No mutable `static` state, hand-rolled singletons, direct `new` for dependencies, global `random`/`np.random`, direct `Instant.now()`/`datetime.now()` in logic.
- Never hard-code the model list in the frontend (NFR-MNT-001); read it from the API.
- Never render HTML from log data (`dangerouslySetInnerHTML`, `v-html`...). Display as text (NFR-SEC-003).
- Never merge new code without tests; never lower check thresholds to pass; never mock what real cheap infrastructure can test (DB uses Testcontainers PostgreSQL 16).
- No patterns just to look nice; no single-implementation interfaces unless at a boundary (ML Service client, LLM provider, clock).

## Reference map

| When you... | Read |
|---|---|
| Write or change any code | `references/01-clean-code-principles.md` |
| Consider a pattern, add a state, add a model, add a score source/LLM | `references/02-design-patterns-guide.md` |
| Create a new file/package, add a shared utility, a cross-component contract | `references/03-reuse-and-structure.md` |
| Plan to write comments, Javadoc, docstrings | `references/04-comments-policy.md` |
| Write tests, configure coverage, `make check` | `references/05-testing-workflow.md` |
| Work on `pipeline/`, `ml-service/`, `tools/` (Python) | `references/06-python-pipeline-ml.md` |
| Work on `web/` (React) | `references/07-frontend-react.md` |
| Prepare to report completion | `references/08-review-checklist.md` |
