# Environment setup – EndpointAD Lab

Sources: SRS 2.4–2.7, NFR-AVL-001, NFR-PRT-001; Planning MAN-ACC-001..006, MAN-DATA-001..006, Appendix A. For the fastest path for team members see `TEAM_SETUP_TRAINING_GUIDE.md`.

## 1. Machine requirements

| Item | Requirement |
|---|---|
| Demo machine | ≥ 4 CPU cores, **16 GiB RAM**, 20 GiB free, no GPU needed |
| Operating system | Linux, Windows (WSL2) or macOS with Docker; `linux/amd64` images (separate note for arm64) |
| Docker | Docker Desktop (Windows/macOS) or Docker Engine + Compose plugin, current stable release |
| Windows | Enable WSL2; create `%UserProfile%\.wslconfig` with `memory=8GB` or more on a 16 GiB machine |
| API development | JDK 21, Maven (wrapper in `api/`) |
| Pipeline/ml-service development | Python 3.12 (SRS says 3.11 – see PRODUCT_STATUS §9 #4) |
| Web development | Node.js LTS + npm |
| Browser | Chrome, Edge, Firefox (latest 2 stable versions), ≥ 1366×768 (demo 1920×1080) |
| Training on full real data | Google Colab High-RAM (recommended, MAN-ACC-006) – a 16 GB laptop is not enough for full LMD-2023 |

Check: `docker compose version`, `docker run hello-world`, `java -version`, `python --version`, `node --version`. Record the Docker version, OS and RAM in the team environment table (MAN-ACC-005).

## 2. Repository

- GitHub `TrinhHoa-23520508/endpointad-lab`, folders: `pipeline/`, `ml-service/`, `api/`, `web/`, `docs/`, `tools/`, `configs/`, `scripts/` (MAN-ACC-001).
- Minimum `.gitignore`: `.env`, `data/`, `artifacts/`, `*.parquet`, `*.evtx`, `*.joblib`, `*.pt` (keep the exception for `data/raw/CHECKSUMS.txt`).
- Protected `main` branch: PR + 1 reviewer.

## 3. Environment variables (`.env`)

Copy `.env.example` → `.env` (`scripts\ead.ps1 setup` does this). **Never commit `.env`**; share it over a private channel (MAN-ACC-004); record the owner/creation date (not the value) in `docs/secrets_owner.md`.

`.env.example` template (Planning Appendix A.1):

```dotenv
# ---- PostgreSQL ----
POSTGRES_DB=endpointad
POSTGRES_USER=endpointad
POSTGRES_PASSWORD=<set a strong password>

# ---- API (Spring Boot) ----
JWT_SECRET=<openssl rand -base64 48>
INGEST_TOKEN=<openssl rand -hex 24>
SEED_ADMIN_PASSWORD=<>=10 characters, letters and digits>
SEED_ANALYST_PASSWORD=<...>
SEED_VIEWER_PASSWORD=<...>
ML_TIMEOUT_MS=200
ML_BATCH_TIMEOUT_MS=10000

# ---- Pipeline / ML Service ----
ANON_KEY=<openssl rand -base64 48>   # the whole team uses the SAME value
ACTIVE_RUN_ID=
LLM_PROVIDER=gemini            # gemini | groq | openrouter  (TBD-02)
LLM_MODEL=<exact model name copied from the provider console>
LLM_API_KEY=<API key - NEVER commit>
LLM_FALLBACK_PROVIDER=groq
LLM_FALLBACK_API_KEY=<...>
```

Generating values (run by a human):

```bash
openssl rand -base64 48   # JWT_SECRET, ANON_KEY (JWT key ≥ 256 bits – NFR-SEC-001)
openssl rand -hex 24      # INGEST_TOKEN (32–64 characters)
# without openssl: python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Check: `docker compose config` reports no missing variables; `git status` does not show `.env`.

Constraints: seed account names (`admin`, `analyst`, `viewer`) 3–32 characters `[a-z0-9._-]`; passwords 10–128 characters with letters and digits. The API creates these 3 accounts automatically when the DB has no users (FR-AUT-004).

## 4. Data (manual steps – done by humans)

Raw data lives in `data/raw/<source>/`, **never** in Git, never submitted.

Automated: `python scripts/fetch_datasets.py` (or `scripts\ead.ps1 fetch-data`, or the Colab notebook) downloads all three sources into the expected layout and writes `data/raw/CHECKSUMS.txt`. Requirements: a Kaggle token (`KAGGLE_USERNAME` + `KAGGLE_KEY` or `~/.kaggle/kaggle.json`, BETH terms accepted once on kaggle.com) and a RAR extractor (Windows 10/11 built-in `tar.exe`, `unrar` on Linux, `7zip` on macOS). Manual equivalent:

```bash
# BETH (MAN-DATA-001) – needs a Kaggle token (MAN-ACC-002)
kaggle datasets download -d katehighnam/beth-dataset -p data/raw/beth --unzip
wc -l data/raw/beth/labelled_*_data.csv

# EVTX-ATTACK-SAMPLES (MAN-DATA-004) – GPL-3.0
git clone --depth 1 https://github.com/sbousseaden/EVTX-ATTACK-SAMPLES data/raw/evtx_attack

# LMD-2023 (MAN-DATA-002): the author's GitHub repo points to a Google Drive folder
# https://drive.google.com/drive/folders/1PkJiGpD0Kn1rV8GC9m2b_eWvqQTSa1eH → LMD-2023/LMD-2023.rar
# Extract the nested "LMD-2023 [1.75M Elements].rar" and keep ONLY
#   "LMD-2023 [1.75M Elements][Labelled]checked.csv" → data/raw/lmd2023/
# Expected: Normal 1,611,619 / EoRS 110,710 / EoHT 30,507 (published 1,611,637 / 110,746 / 30,507, within ±1%)
# If unusable → TBD-01 = ATLASv2 (MAN-DATA-003, arXiv:2401.01341)

# Checksums (MAN-DATA-005) – CHECKSUMS.txt is committed, the data is not
find data/raw -type f -name "*.csv" -exec sha256sum {} \; | sort -k2 > data/raw/CHECKSUMS.txt
```

Expected layout:

```
data/raw/beth/labelled_training_data.csv
data/raw/beth/labelled_validation_data.csv
data/raw/beth/labelled_testing_data.csv
data/raw/lmd2023/LMD-2023_1.75M_Labelled.csv
data/raw/evtx_attack/...        (the clone)
data/raw/CHECKSUMS.txt
```

`docs/data_sources.md` records: name, real URL, download date, who downloaded, license, citation requirements, commit (for git sources).

## 5. Running the whole system (NFR-AVL-001)

```bash
cp .env.example .env              # then fill in the values (human)
mkdir -p artifacts                # put artifacts/<run_id>/ here
docker compose up -d --build      # first time ≤ 10 minutes; with cached images ≤ 2 minutes
docker compose ps                 # db, ml, api, web all healthy
```

Health: API `GET /actuator/health` = UP; ML `GET /health` (only inside the Docker network). Dashboard: http://localhost:8080 (web); API/Swagger: http://localhost:8081/swagger-ui.html.

After start-up: log in as ADMIN → Admin → Import artifact (choose `run_id`) → check that the Model comparison page matches `metrics.json`. Or from the command line: `python scripts/import_artifact.py artifacts/<run_id>` (validates, imports and activates).

Weak machine: run only `web` + `api` pointing at `db`/`ml` on a demo machine in the same LAN (MAN-ACC-005 fallback).

## 6. Developing each component

### pipeline (Python 3.12)

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r pipeline/requirements-train.txt -r pipeline/requirements-data.txt
python -m pipeline.data build --config configs/bench.yaml
python -m pipeline.models run --config configs/exp.yaml
python -m pipeline.models export --config configs/exp.yaml --out artifacts/
python tools/validate_artifact.py artifacts/<run_id> --load
python tools/verify_metrics.py artifacts/<run_id>
python tools/model_report.py artifacts/<run_id>
ruff check pipeline tools && ruff format --check pipeline tools
pytest pipeline tools
```

Full training on Colab (MAN-ACC-006): `pipeline/notebooks/EndpointAD_full_pipeline.ipynb` – see `TEAM_SETUP_TRAINING_GUIDE.md` §2.

### ml-service

```bash
pip install -r ml-service/requirements.txt
ARTIFACT_DIR=../artifacts uvicorn app.main:app --port 8000   # run from ml-service/ with PYTHONPATH=..:.
pytest ml-service
```

### api (Java 21)

```bash
cd api
./mvnw verify            # tests + Testcontainers (needs Docker) + JaCoCo
./mvnw spring-boot:run   # needs PostgreSQL 16 (docker compose up -d db)
```

### web

```bash
cd web
npm ci
npm run dev              # Vite; proxies /api and /ws to the api
npm run dev:mock         # runs against the built-in mock layer, no API needed
npm run lint && npm run test
npm run build            # check: grepping dist/ for LLM keys must return nothing
```

### Combined checks

```bash
make check       # lint + tests of every component (Windows: scripts\ead.ps1 check)
make reproduce   # rebuild benchmark → train → export from raw data
```

## 7. LLM (MAN-ACC-003, TBD-02)

- Create a key in Google AI Studio (Gemini API); copy the **exact model name** from the console into `LLM_MODEL` (not from old guides).
- Record RPM/RPD in `docs/llm_quota.md`; need: 50 explanations × 3 scenarios = 150 precomputed calls + 100 spare for the demo.
- Fallback key from Groq or OpenRouter; test one call through the ML Service with each key.
- No usable key → disable FR-XAI-003 (Medium), keep SHAP, and state it clearly in the report.
