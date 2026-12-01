# EndpointAD Lab – guide for AI sessions

UIT course project: anomaly detection on endpoint logs. Components: `pipeline/` (Python: benchmark + models + artifact), `ml-service/` (internal FastAPI), `api/` (Spring Boot 3, Java 21, PostgreSQL 16), `web/` (React 18 + TS + Vite). Runs with `docker compose`.

Read in this order at the start of a session:
1. `local-docs/PRODUCT_STATUS.md` – where things stand, next steps, session log.
2. `local-docs/README.md` – documentation map; `local-docs/SRS_DIGEST.md` – requirements (original source of truth: `local-docs/SRS_EndpointAD_Lab.pdf`).
3. `docs/contracts/*.md` + `api/src/main/resources/db/migration/` – contracts between components (never change them silently).
4. `.claude/clean-code-skill/SKILL.md` – coding rules + 8-step workflow; `local-docs/SKILL_FEATURE_WORKFLOW.md` – workflow for one FR.
5. `docs/team/TEAM_PLAN.md` – ownership areas when running multiple agents.

Quick commands (Windows: `scripts\ead.ps1 <command>`; Linux: `make <command>`): `setup`, `demo-artifact`, `up`, `check`, `validate <run_id>`, `send-logs`, `fetch-data`, `build-data`, `train`, `report <run_id>`, `import <file>`.
Real data + training for team members: `local-docs/TEAM_SETUP_TRAINING_GUIDE.md` (Colab notebook `pipeline/notebooks/EndpointAD_full_pipeline.ipynb`; shared data/artifacts in Google Drive `endpoint_data/`; code on GitHub `TrinhHoa-23520508/endpointad-lab`).
Python uses `.venv` (3.12 for dev; the ml image is also 3.12 to match the pickle versions used in training – deviates from SRS 3.11, see `docs/team/COORDINATION.md`). Ports: web 8080, api 8081, ml 8000 (internal).

Do not perform MAN-* steps (licenses, real keys, sign-offs, closing TBDs, tagging `results-v1`). Do not commit/push unless the user asks. **Never add a `Co-Authored-By` line (Claude or any AI) to commit messages, and never add a "Generated with Claude Code" line to PRs** – the user is the only commit author. Update `local-docs/PRODUCT_STATUS.md` at the end of each session.

Documentation language: English.
