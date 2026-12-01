# local-docs – Guide set for AI sessions and new team members

This folder lets any AI session (Claude Code) or team member **understand the full context of EndpointAD Lab and continue the implementation** without asking again.

## What EndpointAD Lab is (30 seconds)

A course project (UIT, 2026): a web system running locally with Docker Compose that detects anomalies in endpoint logs. A Python pipeline combines public datasets (BETH – Linux, LMD-2023 – Windows Sysmon, EVTX-ATTACK-SAMPLES – attack samples) into a normalized benchmark, trains 6 models (Isolation Forest, PCA, Random Forest, XGBoost, DeepLog, supervised LSTM) + an ensemble, produces SHAP / ATT&CK / LLM explanations and exports an artifact. A Spring Boot API imports the artifact, receives logs ("log shooting"), calls the ML Service (FastAPI) for scoring, creates alerts and pushes WebSocket updates to an 11-page React dashboard. Target grade 9; scope of 1 week (25/11–01/12/2026).

## Sources of truth (in priority order)

| # | Document | Role |
|---|---|---|
| 1 | `SRS_EndpointAD_Lab.pdf` | **The single source of truth** for requirements (FR/NFR/BR/DR/UC). Code must be traceable to the SRS |
| 2 | `Planning_EndpointAD_Lab (1).pdf` | Schedule D1–D7, gates G0–G5, 41 manual `MAN-*` steps |
| 3 | `SRS_DIGEST.md` | Structured summary of both PDFs – read this instead of the PDFs |
| 4 | The other `.md` files | Status, rules, how to run, how to test, FE–BE mapping |

Conflict between an `.md` and the PDF → the PDF wins, fix the `.md`. Conflict between code and SRS → fix the code, or propose a change per SRS Appendix I.3 (record it in `PRODUCT_STATUS.md`).

## Reading order for a new AI session

1. `PRODUCT_STATUS.md` – where things stand, which decisions are fixed, what comes next.
2. `SKILL_FEATURE_WORKFLOW.md` – the workflow for one feature and the AI/human boundary.
3. `SRS_DIGEST.md` – the requirements relevant to the upcoming work.
4. `CODING_RULES.md` + skill `.claude/clean-code-skill/SKILL.md` – coding rules.
5. Depending on the task: `FRONTEND_BACKEND_MAPPING.md` (API/pages), `TESTING.md` (tests), `SETUP.md` (environment), `RUNBOOK.md` (operations, demo).

## Documentation map

| File | Content | Update when |
|---|---|---|
| `README.md` | This file: overview and index | Documents are added/removed |
| `SRS_DIGEST.md` | All SRS + Planning requirements as tables | The SRS version changes (Appendix I.3) |
| `PRODUCT_STATUS.md` | FR status, TBDs, gates, risks, next steps, session log | **At the end of every working session** |
| `SKILL_FEATURE_WORKFLOW.md` | Step-by-step workflow for one FR, handover template | The workflow changes |
| `CODING_RULES.md` | Project-wide coding rules, Git, secrets, data | The team agrees on new rules |
| `FRONTEND_BACKEND_MAPPING.md` | Page ↔ REST ↔ STOMP ↔ role ↔ FR; ML Service contract | Endpoints/DTOs change |
| `TESTING.md` | Test strategy, mandatory tests per FR, NFR verification | Tests/Test Case IDs are added |
| `SETUP.md` | Environment setup, `.env`, data download, running each component | Commands/environment variables change |
| `TEAM_SETUP_TRAINING_GUIDE.md` | **For team members**: setup, real-data download, automated Colab notebook, best-model selection, artifact import, troubleshooting | The data/training workflow changes |
| `DATA_GUIDE.md` | Details of each dataset, loaders, splits, error codes | The data pipeline changes |
| `TRAINING_GUIDE.md` | Details of training, calibration, ensemble, export, timings | The model pipeline changes |
| `RUNBOOK.md` | Operations, demo, fault drill, release, troubleshooting | The operating procedure changes |

## AI skill

Coding-rules skill: `.claude/clean-code-skill/` (`SKILL.md` + `references/01..08`). Note: Claude Code auto-discovers project skills at `.claude/skills/<skill-name>/SKILL.md`; if the skill does not activate automatically, move the folder to `.claude/skills/endpointad-clean-code/` or ask the AI session to read `SKILL.md` directly.

## Quick glossary

| Term | Meaning |
|---|---|
| Track W / L | Windows branch (LMD-2023 + injected samples) / Linux branch (BETH) |
| T1 / T2 / T3 | Scenarios: Windows same-source time split / Linux unseen hosts / T1 + injected attacks with unseen techniques |
| LIVE, UPLOAD-<jobId> | Scenario of events sent via ingest / upload |
| τ, τens, P1/P2 | Threshold of one model / of the ensemble; threshold policy (max F1 / 99th percentile) |
| ECDF | Normalizes scores to [0,1] using the validation score distribution |
| Margin m | (s − τens)/(1 − τens), determines severity |
| Artifact | The immutable `artifacts/<run_id>/` folder exported by the pipeline (contract DR-03 v1.0) |
| PRECOMPUTED / ONLINE / UNSCORED | Source/state of an event's score |
| MAN-XXX-NNN | A step that must be done by a human (Planning) |
| TBD-NN | A decision awaiting closure (SRS Appendix F) |
| G0–G5 | Planning quality gates |
| N/A | Not applicable / not computable – **not** the same as 0 |
