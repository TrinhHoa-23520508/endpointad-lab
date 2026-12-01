# Agent team plan – runnable MVP on 30/11/2026

MVP goal: `docker compose up -d --build` → log in → ADMIN imports the demo artifact → every dashboard page has data → replay + attack injection + the PRECOMPUTED fallback work; the pipeline runs end to end on synthetic data and there is a guide for running it on real data.

Source of truth: `local-docs/SRS_DIGEST.md` (+ the SRS PDF). Frozen contracts: `docs/contracts/*.md` + `api/src/main/resources/db/migration/V1__init.sql`. Coding rules: `.claude/clean-code-skill/SKILL.md` + references.

## Ownership (edit only inside your own area; to change another area → SendMessage to its owner)

| Agent | Owns | FR |
|---|---|---|
| `pipeline-data` | `pipeline/data/**`, `pipeline/common/**`, `pipeline/tests/data/**`, `configs/bench.yaml`, `configs/attack_rules.yaml`, `configs/evtx_technique_map.csv`, `configs/schema/bench.schema.json`, `local-docs/DATA_GUIDE.md` | DAT-001..010, BEN data |
| `pipeline-models` | `pipeline/models/**`, `pipeline/xai/**`, `pipeline/demo.py`, `pipeline/tests/models/**`, `pipeline/requirements*.txt`, `configs/exp.yaml`, `tools/validate_artifact.py`, `tools/verify_metrics.py`, `tools/make_figures.py`, `tools/tests/**`, `pipeline/notebooks/**`, `local-docs/TRAINING_GUIDE.md` | MDL-001..009, XAI-001..004 (offline) |
| `ml-service` | `ml-service/**` | ING-003 (ML side), XAI-001..004 (online) |
| `api-core` | `api/` except the api-realtime packages; `api/Dockerfile`, `api/mvnw*`, `api/.mvn/**`, `config/SecurityConfig` | AUT-001..004, ING-001, ALT-001..004, HST, OVR, CMP, ATK, BEN, SET, audit |
| `api-realtime` | `com.endpointad.api.{ingest,scoring,alertengine,realtime,replay,upload,explanation,system}` + matching tests | ING-002..006, RPL-001..003, UPL-001..003, XAI-003 (proxy) |
| `web` | `web/**` | 11 dashboard pages |
| lead (main session) | `docker-compose.yml`, `.env.example`, `Makefile`, `scripts/**`, `tools/log_sender.py`, `docs/contracts/**`, `docs/team/**`, `local-docs/PRODUCT_STATUS.md` | Integration, NFR-AVL |

Shared files that already exist (do not change signatures without telling the lead): `pipeline/schema.py`, `pyproject.toml`, `api/pom.xml` (adding a dependency → tell lead + api-core), `common/*`, `auth/JwtService`, `alert/AlertSummary`, `realtime/RealtimePublisher`, `V1__init.sql` (new columns/tables → create your own `V2__<agent>_*.sql`, never edit V1).

## Dependencies

```
pipeline-data ──(PROCESSED_DATA_CONTRACT)──> pipeline-models ──(ARTIFACT_CONTRACT, pipeline.models.runtime.TrackScorer)──> ml-service
                                                    │                                                          │
                                                    └──────── artifacts/<run_id>/ ─────> api-core (import) ──> api-realtime (ML_SERVICE_CONTRACT)
web ──(API_CONTRACT)──> api-core + api-realtime
```

Work in parallel using fixtures: each agent builds its own fake data that follows the contract for its tests, without waiting.

## Coordination protocol

- Questions / proposals to change a contract: SendMessage to the owner + lead; add one line to `docs/team/COORDINATION.md` (date, from, to, content, decision).
- Never delete/overwrite other people's files. Do not commit (the lead commits when the user asks).
- When done: report using the template in `local-docs/SKILL_FEATURE_WORKFLOW.md` §6 (FR, tests, assumptions, open items).
- Do not perform MAN-* steps (licenses, real keys, sign-offs, closing TBDs, tagging results-v1).
