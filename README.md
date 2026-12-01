# EndpointAD Lab

A lab for anomaly detection on endpoint logs (Windows Sysmon / Linux eBPF): a benchmark + 6 models + ensemble, SHAP/ATT&CK/LLM explanations, and a real-time SOC dashboard with replay and attack injection.

## High-level architecture

```mermaid
flowchart LR
    subgraph Client["Users"]
        Browser["Browser<br/>SOC dashboard"]
        Sender["Log Sender<br/>tools/log_sender.py"]
    end

    subgraph Compose["docker compose (local machine)"]
        Web["web · nginx :8080<br/>React 18 + TS + Vite<br/>11 pages, ECharts"]
        API["api · Spring Boot 3 :8081<br/>Java 21 · JWT · REST /api/v1<br/>STOMP /ws · Flyway"]
        ML["ml · FastAPI :8000 (internal)<br/>/predict · /explain · /reload<br/>TrackScorer (6 models + ensemble)"]
        DB[("db · PostgreSQL 16<br/>events, predictions, alerts,<br/>explanations, replay, audit")]
        Vol[/"./artifacts (read-only volume)<br/>&lt;run_id&gt;/ models, predictions,<br/>metrics, SHAP, manifest"/]
    end

    subgraph Offline["Offline training (Colab / powerful machine)"]
        Data["Real data<br/>LMD-2023 · BETH · EVTX-ATTACK-SAMPLES"]
        PData["pipeline.data build<br/>mapping · anonymization · split · T3 injection"]
        PModel["pipeline.models run/export<br/>iforest · pca · rf · xgb · deeplog · lstm_sup<br/>ensemble · SHAP · ATT&CK"]
        Drive[("Google Drive<br/>endpoint_data/")]
    end

    LLM["LLM provider<br/>(optional)"]

    Browser -- "HTTP :8080" --> Web
    Web -- "proxy /api, /ws" --> API
    Sender -- "POST /api/v1/ingest<br/>(INGEST_TOKEN)" --> API
    API -- "JDBC" --> DB
    API -- "HTTP /predict (≤100 events, 200 ms)<br/>fallback PRECOMPUTED → UNSCORED" --> ML
    API -- "artifact import (DuckDB → COPY)" --> Vol
    ML -- "load models" --> Vol
    ML -. "explanations" .-> LLM
    API -- "STOMP: alerts, events,<br/>replay progress" --> Web

    Data --> PData --> PModel
    PModel -- "&lt;run_id&gt;.tar.gz" --> Drive
    Drive -- "scripts/import_artifact.py" --> Vol
```

| Component | Folder | Role |
|---|---|---|
| web | `web/` | React dashboard (Overview, Alerts, Hosts, Models, ATT&CK, Replay, Upload, Benchmark, Admin…); nginx serves static files and proxies `/api`, `/ws` to the api |
| api | `api/` | Business logic: JWT auth + roles, log ingest, scoring through ml (with fallback), alert engine, replay + attack injection, CSV upload, artifact import, audit, real-time STOMP push |
| ml | `ml-service/` | Online scoring with exactly the same `pipeline.models.runtime` code used in training (online score = precomputed score), SHAP top-5, LLM explanations |
| db | PostgreSQL 16 | Schema in `api/src/main/resources/db/migration/` |
| pipeline | `pipeline/`, `tools/`, `scripts/` | Benchmark + training + artifact export following `docs/contracts/ARTIFACT_CONTRACT.md` |

Contracts between components: `docs/contracts/` (API, ML service, artifact, processed data).

## Quick MVP run (synthetic data)

```powershell
# Windows PowerShell (Linux/WSL: make venv / make demo-artifact / make up)
powershell -ExecutionPolicy Bypass -File scripts\ead.ps1 setup          # create .venv, install libraries, create .env
powershell -ExecutionPolicy Bypass -File scripts\ead.ps1 demo-artifact  # generate artifacts/<run_id>-demo000 (a few minutes)
powershell -ExecutionPolicy Bypass -File scripts\ead.ps1 up             # docker compose up -d --build
```

Open http://localhost:8080 → log in as `admin` (password = `SEED_ADMIN_PASSWORD` in `.env`) → **Admin → Import artifact** → choose the demo run_id → Import (or `scripts\ead.ps1 import artifacts\<run_id>`). Then log in as `analyst` to use Replay / Attack injection. Send live logs: `scripts\ead.ps1 send-logs`.

Swagger: http://localhost:8081/swagger-ui.html

## Real data and training

- **Start here (team members):** `local-docs/TEAM_SETUP_TRAINING_GUIDE.md` – you only enter the secret keys and run the
  Colab notebook `pipeline/notebooks/EndpointAD_full_pipeline.ipynb` ([open in Colab](https://colab.research.google.com/github/TrinhHoa-23520508/endpointad-lab/blob/main/pipeline/notebooks/EndpointAD_full_pipeline.ipynb)) (download real data → train → pick the best model
  → export the artifact to Google Drive `endpoint_data/`), then `scripts\ead.ps1 import <run_id>.tar.gz`.
- Local commands: `scripts\ead.ps1 fetch-data | build-data | train | report <run_id> | import <file>`
- Downloading and combining data: `local-docs/DATA_GUIDE.md`
- Training, evaluation, artifact export: `local-docs/TRAINING_GUIDE.md`
- Setup / operations / testing: `local-docs/SETUP.md`, `local-docs/RUNBOOK.md`, `local-docs/TESTING.md`

## Documentation

`local-docs/README.md` (map), `local-docs/SRS_DIGEST.md` (requirements), `docs/contracts/` (contracts between components), `local-docs/PRODUCT_STATUS.md` (progress).
