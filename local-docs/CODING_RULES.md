# Project-wide coding rules – EndpointAD Lab

This is the short version for humans and AI. Detailed rules, examples and checklists live in the skill `.claude/clean-code-skill/` (`SKILL.md` + `references/`). Where the two differ, the skill is more detailed; where the skill differs from the SRS, the SRS wins.

## 1. Fixed stack (SRS 2.5 – do not change without Appendix I.3)

| Component | Technology | Linter/format | Tests |
|---|---|---|---|
| `pipeline/`, `tools/` | Python 3.11 (3.12 in use, see PRODUCT_STATUS §9); scikit-learn, PyOD, XGBoost, PyTorch, SHAP, drain3, python-evtx, pandas, pyarrow | ruff (lint + format) | pytest |
| `ml-service/` | Python 3.11 (3.12 in use), FastAPI | ruff | pytest, FastAPI TestClient |
| `api/` | Java 21, Spring Boot 3.x: Web, Security, Data JPA, WebSocket/STOMP, Flyway; PostgreSQL 16 | Spotless (google-java-format) + Checkstyle | JUnit 5, AssertJ, spring-security-test, Testcontainers |
| `web/` | React 18, TypeScript (strict), Vite, shadcn/ui + Tailwind CSS, Apache ECharts | ESLint | Vitest, React Testing Library, MSW |
| Deployment | Docker Compose: `db`, `ml`, `api`, `web` (nginx) with healthchecks | – | `docker compose up -d` on a clean machine |

Dependency versions must be pinned (`requirements.txt`, `pom.xml`, `package-lock.json`). Any library outside this list is recorded in `PRODUCT_STATUS.md` section 10.

## 2. Traceability

- Every change is tied to an FR/NFR/BR/DR ID. Put the ID in the commit/PR description, in test names (where sensible) and in `PRODUCT_STATUS.md`.
- Do not add features outside the SRS (see `SRS_DIGEST.md` §2 Out of scope). Priority High → Medium → Low.
- Use exactly the numbers, field names, error codes and endpoint names from the SRS. Do not invent synonyms.

## 3. Result-integrity rules (non-negotiable)

- BR-03: never use labels, source metadata or technical identifiers as features.
- BR-04: thresholds and ensemble weights are chosen on validation only; T3 uses T1's τ.
- BR-05: split by host (BETH) or by time (LMD); never random splits.
- BR-06: injected data only in test, injected techniques never in train/val.
- BR-07: replay only the test split of the active artifact.
- BR-08: dashboard/report numbers come from the frozen artifact; no manual edits, no metric-editing feature.
- BR-14: not computable → N/A with a reason, never 0.
- Frozen results (`results-v1`) are never overwritten; experiment changes create a new `run_id`.

## 4. Secrets and data

- Secrets (`JWT_SECRET`, `ANON_KEY`, `INGEST_TOKEN`, `POSTGRES_PASSWORD`, `LLM_API_KEY`, `LLM_FALLBACK_API_KEY`, seed passwords) live only in the server-side `.env`. Never in code, frontend, logs, responses, artifacts, CSV, screenshots or commits.
- AI never generates or writes real secret values; it only updates `.env.example` with placeholders.
- Minimum `.gitignore`: `.env`, `data/`, `artifacts/`, `*.parquet`, `*.evtx`, `*.joblib`, `*.pt` (committed exception: `data/raw/CHECKSUMS.txt`).
- Never commit, submit or publish raw BETH/LMD-2023/EVTX-ATTACK-SAMPLES data. Tests use synthetic fixtures.
- Data sent to an LLM contains only anonymized fields, never true labels.

## 5. General coding rules (skill summary)

- Meaningful names using SRS terminology; units in names (`timeoutMs`, `groupingWindowSeconds`).
- Short functions doing one thing, ≤ 3 parameters, no boolean flag branching, early return, nesting ≤ 2 levels.
- No magic numbers: every SRS threshold is a named constant/config in one place.
- Business logic in domain/pure functions; controllers, route handlers and React components stay thin.
- Errors follow the SRS 3.18 code table; the API returns Problem Details `{code, status, message, details, traceId}` from a single handler.
- Time via `Clock`/parameters; randomness via explicit seeds.
- Comments: none by default; only "why" or a requirement reference (`// BR-04: ...`). No dead code, banners or history.
- Never render HTML from log data; parameterized queries; escape CSV injection.
- The frontend never hard-codes the model list; never calls the ML Service/LLM directly.
- The ML Service has no DB access and publishes no port to the host.

## 6. Tests

- New code ships with tests in the same change; the FR acceptance criterion is the first test (list in `TESTING.md`).
- Each behaviour: happy path + edges + errors; idempotent operations are tested by sending twice; state machines test forbidden transitions.
- DB tests use Testcontainers PostgreSQL 16; tests never call real Kaggle/LLM.
- `make check` (lint + tests of every component + 4 integrity tests) must be green before reporting done and before gate G4.

## 7. Git and review

- Branch `main` is protected: merges only via pull request, ≥ 1 reviewer (MAN-ACC-001). If the GitHub plan does not support it: convention "never push directly to main".
- Branch names: `feat/<fr-id>-<short-description>` (e.g. `feat/fr-ing-005-severity`), `fix/...`, `chore/...`, `docs/...`.
- Commit message: short first line, with the requirement ID when there is one (`feat(alert): FR-ING-005 group alerts by host`). Experiment configs after MAN-EXP-001 use messages with a reason.
- **No `Co-Authored-By` trailers for Claude or any AI** in commit messages, and no "Generated with Claude Code" lines in PRs.
- Mandatory cross-review (MAN-SYS-006): `split`, `calibrate`, `ensemble`, `evaluate`, `SecurityConfig`, `AlertStateMachine`, `ReplayService`. Reviewers cite the FR ID in their comments.
- AI commits/pushes only when the user asks. Before pushing: no `.env`, raw data or artifacts in `git status`.

## 8. Documentation that travels with code

In the same change as the code, update: `PRODUCT_STATUS.md` (always), `FRONTEND_BACKEND_MAPPING.md` (endpoints/DTOs/topics), `TESTING.md` (Test Case IDs), `SETUP.md` (environment variables, install commands), `RUNBOOK.md` (operating commands), `pipeline/README.md` and the root `README.md` (SRS 2.6) when they exist. Documentation is written in English.
