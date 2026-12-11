# Team guide: setup → download real data → train → pick the best model → import into the dashboard

This document is for people who **do not need to read the code**. Follow it in order. Technical details are in
`DATA_GUIDE.md` (data) and `TRAINING_GUIDE.md` (models); this file is the shortest path.

> **Principle:** you only (1) enter the secret keys and (2) press run. Every other step is done by scripts/the notebook.

---

## 0. The big picture

```
 Real data                           Training (Colab or a powerful machine)                Your machine (Docker)
 ─────────                           ──────────────────────────────────────               ─────────────────────
 LMD-2023  (author's Google Drive) ─┐
 BETH      (Kaggle)                ─┼─► fetch_datasets ─► pipeline.data build ─► pipeline.models run
 EVTX-ATTACK-SAMPLES (GitHub)      ─┘                     (benchmark)            (6 models × seeds,
                                                                                  best seed chosen automatically)
                                                                                       │
                                                          export + validate + verify ◄─┘
                                                                   │
                                               <run_id>.tar.gz ────┴──► scripts/import_artifact.py ─► Dashboard
                                               (stored in Drive endpoint_data/artifacts)               http://localhost:8080
```

| Item | Where |
|---|---|
| Source code | GitHub `TrinhHoa-23520508/endpointad-lab` (branch `main`) |
| Downloaded data, benchmark, trained artifacts | Shared Google Drive folder **`endpoint_data/`** (`raw_cache/`, `processed/`, `artifacts/`) |
| Automated notebook | `pipeline/notebooks/EndpointAD_full_pipeline.ipynb` |
| Scripts | `scripts/fetch_datasets.py`, `scripts/import_artifact.py`, `tools/model_report.py` |

---

## 1. One-time preparation (each team member)

### 1.1 Accounts and access

| Task | How | Notes |
|---|---|---|
| GitHub | The repo is public; the team lead adds you as a collaborator if you need to push | If the repo becomes private, create a read-only *fine-grained token* for the notebook |
| Kaggle | Sign up at kaggle.com → open https://www.kaggle.com/datasets/katehighnam/beth-dataset → click **Download** once (accepts the terms) → *Settings → API → Create New Token* → download `kaggle.json` | `kaggle.json` contains `username` and `key` |
| Google Drive | Open the `endpoint_data` folder link from the team lead → **Organize → Add shortcut → My Drive** | So Colab sees the path `/content/drive/MyDrive/endpoint_data` |
| `ANON_KEY` | Ask the team lead over a private channel (never in a public group chat) | **The whole team uses the SAME value**, otherwise anonymized hosts/users differ between runs |

### 1.2 Software on your machine (to run the dashboard)

| Software | Version | Check |
|---|---|---|
| Git | any | `git --version` |
| Docker Desktop (Windows/macOS) or Docker Engine + Compose (Linux) | Compose v2 | `docker compose version` |
| Python | **3.12** | `py -3.12 --version` (Windows) / `python3.12 --version` |
| Free RAM | ≥ 6 GB for Docker | ml-service ~1–2 GB, PostgreSQL, API |

You only need Java 21/Maven/Node 20 if you **modify** api/web (Docker builds them, nothing to install).

### 1.3 Get the code and run the demo

```powershell
git clone https://github.com/TrinhHoa-23520508/endpointad-lab.git
cd endpointad-lab
scripts\ead.ps1 setup            # create .venv (Python 3.12), install libraries, create .env from .env.example
```
Linux/macOS: `make venv && cp .env.example .env`.

Edit `.env` (Notepad/VS Code). At minimum change: `POSTGRES_PASSWORD`, `JWT_SECRET`, `INGEST_TOKEN`, the 3 `SEED_*` passwords, and `ANON_KEY` (the team's shared value).
Random string: `python -c "import secrets; print(secrets.token_urlsafe(48))"`.

```powershell
scripts\ead.ps1 demo-artifact    # ~5 minutes: synthetic demo artifact (no real data needed)
scripts\ead.ps1 up               # docker compose up -d --build (first time 5–15 minutes)
scripts\ead.ps1 import artifacts\20261201-XXXX-demo000   # or Admin → Import artifact in the web UI
```
Open http://localhost:8080 and log in as `admin` / the `SEED_ADMIN_PASSWORD` from `.env`.

---

## 2a. Recommended for the full run: the same notebook on Kaggle (free, 30 GB RAM, runs overnight)

Free Colab has ~12.7 GB RAM, which is not enough for the full LMD-2023 + BETH run (the process is killed with
`exit -9`). Kaggle notebooks give 30 GB RAM and 4 CPUs for free, and a *committed* run keeps going on Kaggle's servers
for up to 12 hours with the browser closed.

One-time: a Kaggle account with a **verified phone number** (needed for Internet access in notebooks).

1. kaggle.com → *Create → New Notebook* → *File → Import Notebook* → *GitHub* (or *Link*) →
   `https://github.com/TrinhHoa-23520508/endpointad-lab/blob/main/pipeline/notebooks/EndpointAD_full_pipeline.ipynb`.
2. Right panel → *Session options*: **Accelerator: None** (CPU; the code does not use a GPU), **Internet: On**.
3. Right panel → *Add Input* → search **beth-dataset** (author katehighnam) → *Add*. The notebook copies BETH from
   there, so **no Kaggle API token is needed**.
4. *Add-ons → Secrets* → add **`ANON_KEY`** (the team's shared value) → tick *Attached* for this notebook.
5. Leave the settings cell as it is (`PROFILE = "auto"` picks `full` on 30 GB, `DATA_ONLY = False`).
6. Optional quick check: *Run all* interactively and stop it once the "Benchmark report" cell has printed.
7. **Save Version → Save & Run All (Commit) → Save.** Close the browser if you like. Kaggle emails you when it finishes.
8. Open the notebook → *Output* (or the version's *Data* tab) → download from `endpoint_data/`:
   `artifacts/<run_id>.tar.gz`, `.tar.gz.sha256`, `<run_id>-model_report.md`, `<run_id>-figures/`,
   `<run_id>-notebook.log`, and `processed/dataset_package-<code>.zip` (the dataset submission package).
9. On your machine: `scripts\ead.ps1 up`, then `.venv\Scripts\python.exe scripts\import_artifact.py <path>\<run_id>.tar.gz`,
   then `.venv\Scripts\python.exe tools\check_dashboard_consistency.py artifacts\<run_id>`.

What the notebook does differently on Kaggle: it clones the repo into `/tmp`, creates a separate **Python 3.12**
environment with `uv` (the models must be trained with 3.12, like ml-service) so Kaggle's preinstalled packages are
untouched, copies BETH from `/kaggle/input`, and writes only the results to `/kaggle/working/endpoint_data` (the Output).
Expected time with `full` on 4 CPUs: about 6–10 hours (the sequence models are capped at 30 minutes per seed).
Kaggle stops a session after 12 hours and then keeps **no** output, so the notebook protects the overnight run:

- `full` may train until 8.5 h after the notebook started; if it is not done by then (or runs out of memory), it is
  stopped and the notebook trains with `fast` instead (1 seed, about 2–3 hours), then exports as usual. The artifact's
  `deviations` and the model report then say "profile 'fast' after 'full' ran out of time/memory" – state it in the
  report, or run again later with more time.
- The combined benchmark (`processed-*.tar`, license-restricted data) is kept in `/tmp`, not in the Output; only the
  dataset package (documentation, no raw data) and the results are saved.
- Keep the notebook **private** on Kaggle (default). The artifact contains anonymized test events.

## 2. Option A: the same notebook on Google Colab (full run needs Colab Pro High-RAM)

1. Open the notebook in Colab with one click: <https://colab.research.google.com/github/TrinhHoa-23520508/endpointad-lab/blob/main/pipeline/notebooks/EndpointAD_full_pipeline.ipynb>
   (the repo is public, so no `GITHUB_TOKEN` is needed). *File → Save a copy in Drive* if you want to keep edits.
2. Click the 🔑 **Secrets** icon in the left bar and add (enable *Notebook access* for each secret):

   | Secret | Required |
   |---|---|
   | `KAGGLE_USERNAME`, `KAGGLE_KEY` | yes |
   | `ANON_KEY` | yes (the team's shared value) |
   | `GITHUB_TOKEN` | only if the repo is private |
   | `LLM_PROVIDER` (gemini/groq/openrouter), `LLM_MODEL`, `LLM_API_KEY` | no – empty means template explanations |

3. *Runtime → Change runtime type*: **CPU**, enable **High-RAM** if available (Colab Pro). No GPU needed (sequence models run on CPU).
4. First settings cell: keep `PROFILE = "auto"` (picks `full` with ≥ 24 GB RAM, otherwise `fast`), or choose one yourself.
5. **Runtime → Run all**. Allow Colab to access Google Drive when asked.
6. At the end: the artifact is in Drive `endpoint_data/artifacts/<run_id>.tar.gz` (+ `.sha256`, `-model_report.md`, ROC/PR figures, the run log) and is downloaded to your computer.
7. Apply it on your machine: `scripts\ead.ps1 up`, then `.venv\Scripts\python.exe scripts\import_artifact.py <path>\<run_id>.tar.gz`, then `.venv\Scripts\python.exe tools\check_dashboard_consistency.py artifacts\<run_id>`.

What the notebook does, cell by cell: settings → secrets → code + work folder → libraries and a RAM/disk check → download the 3 datasets → verify the raw data (LMD label counts vs. the published numbers, BETH files, EVTX samples) → combine into the benchmark (`pipeline.data build`) + benchmark/leakage report → train all models and pick the best seed on validation → export, `validate_artifact`, `verify_metrics`, model comparison table + figures → save/download → apply to the project.

The notebook is **resumable**: if Colab disconnects, press *Run all* again – the data archives (`raw_cache/`) and the benchmark (`processed/processed-<code>.tar`) are restored from Drive, not downloaded/rebuilt.

| Profile | Seeds | Sequence models | Data | Estimated time | RAM |
|---|---|---|---|---|---|
| `full` | 13, 42, 2026 | ≤10 epochs, limit 30 minutes/seed/model | all | 3–6 hours (High-RAM, 8 CPUs) | ≥ 24 GB |
| `fast` | 42 | 3 epochs, limit 15 minutes | all | ~1–1.5 hours | ~12–16 GB (free Colab: not yet measured, see §6 if RAM runs out) |
| `quick` | 42 | 1 epoch | 1/5 of the rows | ~10 minutes | ~8 GB – **smoke test only, never for the report** (recorded in `manifest.deviations`) |
| `auto` (default) | `full` if RAM ≥ 24 GB, otherwise `fast` | | | | |

**Dataset first, training later:** set `DATA_ONLY = True` in the settings cell. The notebook downloads, verifies and combines the data, writes `dataset_package-<code>.zip` (datasheet, statistics, split and leakage reports, attack library, checksums, configs – no raw data, BR-02) to `endpoint_data/processed/`, downloads it, and stops. Set `DATA_ONLY = False` and *Run all* again to train: the combined benchmark is reused from Drive. `PACKAGE_PROCESSED_DATA = True` also adds the processed parquet files (team-internal only).

**Running the same notebook locally** (Jupyter / VS Code, from inside the repo with the `.venv` kernel): it detects that it is not on Colab, uses the repo itself and `data/notebook_work/` as the work folder, reads `ANON_KEY` from `.env`, and in the last step imports the artifact straight into the running `docker compose` stack and checks the dashboard numbers. Every setting can also be given as an environment variable `EAD_<NAME>` (for example `EAD_PROFILE=quick`).

Tested 2026-12-10 headlessly on the team machine with `quick`: real LMD-2023 + real EVTX-ATTACK-SAMPLES + a stand-in BETH (no Kaggle token on that machine) – see `PRODUCT_STATUS.md` for timings.

---

## 3. Option B: run on your own computer (needs ≥ 24 GB RAM for the full LMD-2023)

```powershell
# (1) Download real data: LMD-2023 + BETH + EVTX  (needs KAGGLE_USERNAME/KAGGLE_KEY or ~/.kaggle/kaggle.json)
$env:KAGGLE_USERNAME = "..."; $env:KAGGLE_KEY = "..."
scripts\ead.ps1 fetch-data
# (2) Build the benchmark (reads ANON_KEY from .env)                         ~2 minutes
scripts\ead.ps1 build-data
# (3) Train + export the artifact (configs/exp.yaml, online_seed: auto)       several hours
scripts\ead.ps1 train
# (4) Comparison table + best model
scripts\ead.ps1 report <run_id>
# (5) Import into the running dashboard
scripts\ead.ps1 import artifacts\<run_id>
```
Linux/macOS: `make fetch-data build-data train`, `make report RUN=<run_id>`, `make import FILE=artifacts/<run_id>`.

RAR extractor for LMD-2023: Windows 10/11 uses the built-in `tar.exe`; Linux `sudo apt-get install unrar`; macOS `brew install 7zip`.

---

## 4. How the data is downloaded (for checking when something fails)

| Source | Downloaded from | What is taken | Placed in |
|---|---|---|---|
| LMD-2023 | The author's Google Drive (the GitHub repo `ChristosSmiliotopoulos/Lateral-Movement-Dataset--LMD_Collections` points there), file `LMD-2023/LMD-2023.rar` ~345 MB | From the nested RAR: `LMD-2023 [1.75M Elements] Checked/Labelled LMD-2023/LMD-2023 [1.75M Elements][Labelled]checked.csv` (~1 GB, 1,752,836 rows). **Not** the "Labelled Subsets" (duplicate rows) or the Preprocessed version | `data/raw/lmd2023/LMD-2023_1.75M_Labelled.csv` |
| BETH | Kaggle `katehighnam/beth-dataset` | `labelled_training_data.csv`, `labelled_validation_data.csv`, `labelled_testing_data.csv` | `data/raw/beth/` |
| EVTX-ATTACK-SAMPLES | `git clone --depth 1 https://github.com/sbousseaden/EVTX-ATTACK-SAMPLES` (GPL-3.0) | the whole repo (278 .evtx files) | `data/raw/evtx_attack/` |

After downloading, `data/raw/CHECKSUMS.txt` is written; later `build` runs stop if a file has changed.

**Properties of the real LMD-2023 already handled in code (2026-12-01):**
- Numeric labels: `0` = Normal (1,611,619), `1` = EoRS (110,710), `2` = EoHT (30,507) – match the published numbers within ±0.1%.
- Two time columns: `SystemTime` (full date-time) and `UtcTime` (only "mm:ss.f") → the pipeline picks `SystemTime` automatically.
- Fields that do not belong to the event type are filled with `"0"` (e.g. CommandLine of Event 3) → treated as empty.
- **Every attack event is in the last 2 days** (6–8/12/2023) → a 60/20/20 time split cannot give val/test enough positives.
  The pipeline uses the `interleaved_blocks` fallback (100 consecutive blocks, 6/2/2 interleaved, blocks with attacks assigned separately).
  This **deviates from SRS FR-DAT-007**, is recorded in `split_report.json`/the datasheet, and **awaits team-lead review (MAN-REV-006)**.
  To run strictly per SRS: `configs/bench.yaml → track_w.split_fallback: none` (the build then stops with `SPLIT_INFEASIBLE`).

---

## 5. How the "best model" is chosen

Each run trains **all 6 models** on each track, for each seed:

| Model | Type | Track W (LMD, T1/T3) | Track L (BETH, T2) |
|---|---|---|---|
| iforest | unsupervised | ✔ | ✔ |
| pca | unsupervised | ✔ | ✔ |
| rf | supervised | ✔ | N/A – BETH train has no evil labels (per SRS) |
| xgb | supervised | ✔ | N/A – same reason |
| deeplog | sequence, unsupervised | ✔ | ✔ |
| lstm_sup | sequence, supervised | ✔ | N/A – same reason |

Three "pick the best" layers, **all on the validation set only** (choosing on test would be leakage – forbidden by the SRS):

1. **Threshold τ of each model** – max F1 on val (P1) or the 99th percentile of negative scores (P2).
2. **Ensemble weights** – grid {0; 0.25; …; 1}, choose the set with the highest val AUC-PR.
3. **Seed deployed to the dashboard** – `online_seed: auto` (default in `configs/exp.yaml`): after all seeds are trained,
   choose the seed with the highest val AUC-PR of the ensemble (tie → 42). Recorded in `manifest.json → online_seed` and `deviations`.

Reporting **on test** (for writing the report, not for choosing): `tools/model_report.py artifacts/<run_id>` prints a table of
AUC-PR/AUC-ROC/F1/Precision/Recall/FPR (mean ± std over seeds) for each scenario T1/T2/T3 and a
"Best model per scenario" line. On the dashboard: the **Models** page.

---

## 6. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `Missing Kaggle token` / 403 when downloading BETH | Secret not set or the dataset terms not accepted | §1.1; re-check `KAGGLE_USERNAME`/`KAGGLE_KEY` |
| `Could not download LMD-2023.rar` | Google Drive limits downloads of large files | Wait a few hours, or download it manually from the author's Drive folder and put it in `endpoint_data/raw_cache/LMD-2023.rar` (Colab) / `data/cache/LMD-2023.rar` (local), then rerun |
| `No RAR extraction tool` | unrar/7z/bsdtar missing | §3 |
| `CONFIG_INVALID … ANON_KEY` | ANON_KEY missing | Add the secret / the line in `.env` |
| `DATA_SOURCE_MISSING … checksum` | Files in `data/raw` changed after CHECKSUMS was written | Delete `data/raw/CHECKSUMS.txt` and run `fetch-data` again |
| `SPLIT_INFEASIBLE` | `split_fallback: none` is set | §4 |
| `leakage_verdict: FAIL` (adversarial AUC ≈ 1.0) | Injected EVTX events differ from the LMD background in empty fields/timing | **Does not stop the run.** Note it in the report, await MAN-REV-005. T3 results must be read together with this warning |
| `MemoryError` / Colab "Your session crashed … RAM" | LMD feature matrix ~4 GB (float32) + models | Enable High-RAM; or `PROFILE="fast"`; or temporarily disable a heavy model: `models.rf.enabled: false` in `configs/exp.yaml` |
| Sequence model shows `TIMEOUT` | Exceeded `timeout_minutes` | The best checkpoint was used – accept it, or raise the limit |
| `validate_artifact` FAIL | Artifact missing files/breaks the contract | Read the FAIL lines; rerun `run` + `export` |
| Import says `API does not see <run_id>` | The artifact is not in the `./artifacts` folder mounted by docker | Extract into the repo's `artifacts/` (the script does this automatically for a `.tar.gz`) |
| Online scores differ from precomputed ones | Library versions differ from training | The Colab/training machine must install exactly `pipeline/requirements.txt`; ml-service uses Python 3.12 |

---

## 7. Suggested division of work

| Role | Tasks | Documents |
|---|---|---|
| Team lead | Holds `ANON_KEY` and the real `.env`; reviews `configs/attack_rules.yaml`, `configs/evtx_technique_map.csv`, the leakage report and the `interleaved_blocks` split policy; closes TBD-01..03 | `PRODUCT_STATUS.md` §9, `DATA_GUIDE.md` §4 |
| Data/model runner | Runs the notebook (§2), puts the artifact on Drive, shares `model_report.md` | this file |
| Demo presenter | `scripts\ead.ps1 up` + `import` the latest artifact from Drive, runs Replay/Log Sender | `RUNBOOK.md` |
| Report writer | Takes tables from `model_report.md`, figures from `<run_id>-figures/`, the datasheet from the artifact | `TRAINING_GUIDE.md` §10 |

**Never** commit `.env`, `kaggle.json`, `data/` or `artifacts/` to GitHub (already in `.gitignore`).
