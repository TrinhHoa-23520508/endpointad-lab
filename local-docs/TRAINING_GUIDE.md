# Training and artifact export guide (`pipeline.models`)

Scope: FR-MDL-001..009, FR-XAI-001..004 (offline part). Read after `local-docs/DATA_GUIDE.md`, which explains how to create `data/processed/`. For the shortest path for team members see `TEAM_SETUP_TRAINING_GUIDE.md`.
Contracts: input per `docs/contracts/PROCESSED_DATA_CONTRACT.md`, output per `docs/contracts/ARTIFACT_CONTRACT.md` (version 1.0).

## 1. Environment

```bash
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r pipeline/requirements-train.txt   # Windows
# Linux/macOS: .venv/bin/python -m pip install -r pipeline/requirements-train.txt
```

- `pipeline/requirements.txt` contains the libraries needed to **load and score** an artifact (ml-service installs this file). `scikit-learn==1.9.1` and `xgboost==3.4.1` are pinned because models are saved with joblib/pickle: the training versions must equal the versions in ml-service. The actual versions are recorded in `manifest.json → libs`.
- `pipeline/requirements-train.txt` adds httpx (LLM calls), matplotlib (figures), pytest and ruff.
- CPU torch is installed from `https://download.pytorch.org/whl/cpu`. Without torch, deeplog and lstm_sup get `status=N/A`, `reason=TORCH_UNAVAILABLE`; the other models run normally.
- Run every command **from the repo root**.

## 2. Quick run: synthetic demo artifact

```bash
.venv/Scripts/python.exe -m pipeline.demo --out artifacts
# Windows: scripts\ead.ps1 demo-artifact     Linux: make demo-artifact
```

This generates synthetic data (`pipeline.data synth`, seed 42) into `data/processed-demo/`, trains with `configs/exp.demo.yaml`, and exports `artifacts/<yyyyMMdd-HHmm>-demo000/` with `.tar.gz` and `.sha256`. The manifest has `synthetic: true` and the dashboard shows a "SYNTHETIC DEMO DATA" banner. It takes about 2–6 minutes on an 8–20 thread CPU. If the data already exists, add `--skip-synth`.

## 3. Running on real data

1. Follow DATA_GUIDE: `python -m pipeline.data build --config configs/bench.yaml`. Output: `data/processed/track_W.parquet`, `track_L.parquet`, `injected_T3.parquet` and `bench/*`.
2. Train, calibrate, evaluate and precompute explanations:
   ```bash
   .venv/Scripts/python.exe -m pipeline.models run --config configs/exp.yaml
   ```
   Output goes to `data/work/<run_id>/`, with exactly the artifact folder tree. The command writes atomically: a failure midway never overwrites an earlier run.
3. Export the artifact:
   ```bash
   .venv/Scripts/python.exe -m pipeline.models export --config configs/exp.yaml --out artifacts/
   # pick a specific run: --run-id 20261201-0930-a1b2c3d
   ```
   Copies the run to `artifacts/<run_id>/` and creates `<run_id>.tar.gz` plus `<run_id>.tar.gz.sha256` (FR-MDL-009). `run_id` has the form `yyyyMMdd-HHmm-<git short>`; without git the suffix is `nogit00`.
4. Verify (mandatory before importing) – then print the comparison table with `python tools/model_report.py artifacts/<run_id>`:
   ```bash
   .venv/Scripts/python.exe tools/validate_artifact.py artifacts/<run_id> --load   # PASS/FAIL per item, exit 0/1
   .venv/Scripts/python.exe tools/verify_metrics.py artifacts/<run_id>             # recompute metrics + ensemble, error < 1e-6
   .venv/Scripts/python.exe tools/make_figures.py artifacts/<run_id> --out figures/ # ROC/PR PNGs for the report (optional)
   ```
   The first two are combined as `make validate RUN=<run_id>` (or `scripts\ead.ps1 validate <run_id>`).
5. Import into the dashboard with one command: `python scripts/import_artifact.py artifacts/<run_id>` (or `<run_id>.tar.gz`; checks sha256 → validates → imports → activates via the API). Manual way: copy `artifacts/<run_id>/` into the artifact folder mounted by docker compose (default `./artifacts`), log in as ADMIN, go to **Admin → Import artifact**, pick the `run_id` and activate it. ml-service then receives `POST /reload` (see `RUNBOOK.md` §2).

## 4. Steps inside `run`

| Step | What it does | ID |
|---|---|---|
| Features | Fit **on train only**: hour of day (sin/cos), one-hot `event_category` and the 30 most frequent `event_code`s, command-line length/entropy/special characters, `num_args`, target properties (IP, port < 1024, system folder, executable), failed `outcome`, rarity of process/parent/parent→child pair/log key (−log train frequency), TF-IDF character 3–5-grams of `command_line` (500 dimensions). Log key = (`event_code`, `process_name` if in the top 200, otherwise `OTHER`). Using a forbidden field (BR-03) → `FEATURE_FORBIDDEN`. Stored as float32 | FR-MDL-001 |
| Classic | iforest, pca, rf, xgb with hyperparameters per SRS Table 23. rf/xgb on T2 → N/A `NO_POSITIVE_IN_TRAIN` | FR-MDL-002 |
| Sequence | DeepLog (h=10, g=9, only label-0 train windows, early stopping on val next-key loss) and lstm_sup (BiLSTM + attention, window 50, early stopping on val AUC-PR). Causal scoring, see §7 | FR-MDL-003 |
| Calibration | ECDF with 1001 quantiles of raw scores on **validation** (rounded to 9 decimals); P1 (val ≥ 30 positives): τ maximizing F1; P2: τ = 99th percentile of val negatives. T3 uses T1's τ | FR-MDL-004 |
| Ensemble | Grid w ∈ {0; 0.25; 0.5; 0.75; 1} (sum 1), choose the set with the highest val AUC-PR (P1); T2 uses uniform weights | FR-MDL-005 |
| Seed selection | `online_seed: auto` → the seed with the highest validation AUC-PR of the ensemble is exported for online use | – |
| Evaluation | Every (scenario × model × seed × full/dedup); ROC/PR; 101-threshold grid; per-technique recall for T3 | FR-MDL-006/007 |
| Ablation | single, uniform ensemble, optimal ensemble, leave-one-out, on T1 and T3 | FR-MDL-008 |
| Explanations | TreeSHAP top-5 (xgb for W, iforest for L) for events with ensemble ≥ τens, with an additivity check recorded in `manifest.xai`; ATT&CK candidates in the order injected (HIGH) > LMD label (MEDIUM) > rule (LOW); explanations for the top-50 alerts per scenario | FR-XAI-001..004 |

## 5. `configs/exp.yaml` explained

| Key | Meaning |
|---|---|
| `data_dir`, `work_dir` | Input folder (processed) and the folder holding intermediate runs |
| `seeds`, `online_seed` | Default {13, 42, 2026}. `online_seed: auto` (the default in `exp.yaml`) = after training every seed, pick the seed with the highest **validation** AUC-PR of the ensemble (mean over tracks that have positives in val; tie → 42) and export that seed's models; recorded in `manifest.online_seed` + a `deviations` line. Can be fixed to 13/42/2026 (must be in `seeds`). Auto mode keeps every seed's models in RAM until selection (code: `pipeline/models/select.py`) |
| `synthetic` | `true` for synthetic data (recorded in the manifest) |
| `git_commit` | `auto` (from `git rev-parse`) or a fixed string (the demo uses `demo000`) |
| `features.*` | TF-IDF dimensions, n-grams, top event_codes, top-200 processes. `beth_flags` defaults to `false`: ml-service does not receive `beth_*` columns, so enabling it would make online T2 scores differ from precomputed ones. Only enable it for a separate research report |
| `calibration.*` | Number of quantiles (1001), minimum positives for P1 (30), P2 quantile (0.99) |
| `ensemble.grid` | Weight values in the grid |
| `models.<id>` | Hyperparameters; `enabled: false` → N/A `DISABLED_IN_CONFIG`. Sequence models also have `max_epochs`, `patience`, `timeout_minutes` (30 minutes/seed; exceeded → stop, use the best checkpoint, record `TIMEOUT` in deviations) and `neg_stride` (lstm_sup: keep 1/k of negative windows) |
| `xai.*` | SHAP top-k, additivity sample size, number of alerts sent to the LLM (50), alert grouping gap (60 s), ATT&CK rules file and `include_draft_rules` (`true` only in the demo profile because the rules are not yet reviewed under MAN-REV; when enabled, deviations say so) |

`configs/exp.demo.yaml` is identical except: data in `data/processed-demo`, sequence models run 3 epochs, `neg_stride: 4`, `synthetic: true`, `include_draft_rules: true`, `online_seed: 42`.

## 6. LLM explanations (optional)

Without a key the pipeline generates deterministic template texts (`llm_model: "template"`) from SHAP and the technique; faithfulness is computed per FR-XAI-004. To call a real LLM during precompute, set environment variables before `run`:

```bash
LLM_PROVIDER=gemini|groq|openrouter  LLM_MODEL=<model name>  LLM_API_KEY=<key>
```

Fixed parameters: prompt `v1`, temperature 0.2, timeout 20 s, at most 1 retry. Output that fails the schema → that alert uses the template. Keys are read only from env, never written to logs or artifacts (BR-13). Creating keys is a manual human step (MAN).

## 7. Sequence models and Google Colab

**Recommended (2026-12-01):** the automated notebook `pipeline/notebooks/EndpointAD_full_pipeline.ipynb` – clones the repo, downloads the real data, builds, runs (online_seed auto), exports, validates, verifies, runs `tools/model_report.py` and saves to Drive `endpoint_data/`. The user only enters secrets. See `TEAM_SETUP_TRAINING_GUIDE.md` §2. The older `train_sequence.ipynb` (manual zip upload) is kept.

DeepLog and lstm_sup scores are **causal**: each event uses at most the 50 previous keys of the same host, in (ts, event_uid) order. This makes precomputed scores equal to online scores in ml-service, which keeps a 50-key buffer per host. DeepLog needs ≥ 10 previous keys; lstm_sup needs 50. Events without enough history have no sequence score: that model is excluded from the event's ensemble (weights renormalized) and from its own metrics. This is recorded in `manifest.deviations`.

On real data (LMD-2023 ~1.75 million events) sequence training on a laptop CPU can take hours; use Colab. Manual alternative with the older notebook:

1. Open `pipeline/notebooks/train_sequence.ipynb` on Colab with a High-RAM runtime.
2. Upload `endpointad-src.zip` (`git archive -o endpointad-src.zip HEAD`) and `processed.zip` (zip of `data/processed/`).
3. Run the cells in order: install libraries → `pipeline.models run` → `export` → `validate_artifact` + `verify_metrics` → download `<run_id>.tar.gz` and `.sha256`.
4. Locally: `python scripts/import_artifact.py <run_id>.tar.gz`.

The notebooks run the same CLI as a local machine, so the artifact follows the contract. Note: scikit-learn/xgboost/torch versions on Colab must equal `pipeline/requirements.txt`.

## 8. Expected run times

Measured 2026-12-01 (16-thread laptop, 16 GB RAM): `pipeline.data build` on the full LMD-2023 + real EVTX = 90 seconds.
`pipeline.models run` on **1/5** of LMD-2023 (350k W events), 2 seeds, sequence models 1 epoch = 5.6 minutes; rf ≈ 35 s/seed, xgb ≈ 31 s/seed.
The full LMD-2023 **does not fit on a 16 GB machine** (feature matrix ~4 GB float32 + models) → use Colab High-RAM.
Features are stored as float32 (`features.FEATURE_DTYPE`); PCA scores in float64 per chunk so scores do not depend on batch size.

| Configuration | Time |
|---|---|
| Synthetic demo (≈100k events, 3 seeds, sequence 3 epochs) | 2–6 minutes |
| Real data, classic models only, 3 seeds | 20–60 minutes (TF-IDF and rf are the most expensive) |
| Real data, plus DeepLog + lstm_sup ≤ 10 epochs | 1–4 hours on CPU; Colab High-RAM is faster. Limit 30 minutes/seed/model |
| `pytest pipeline/tests/models tools/tests` | ≈ 1–2 minutes |

## 9. Troubleshooting by code

| Code / reason | Exit | Cause | Fix |
|---|---|---|---|
| `CONFIG_INVALID` | 2 | Missing `data_dir`/`work_dir`, unknown model key, `online_seed` not in `seeds` (and not `auto`), wrong type | Fix the YAML following `configs/exp.yaml` |
| `DATA_SOURCE_MISSING` | 3 | Neither `track_W.parquet` nor `track_L.parquet` exists. If one track is missing it is skipped, its scenario becomes N/A and validate will FAIL | Run `pipeline.data build` or `synth` |
| `DATA_SCHEMA_MISMATCH` | 4 | A required column or split is missing | Compare with PROCESSED_DATA_CONTRACT, rerun pipeline.data |
| `FEATURE_FORBIDDEN` | 7 | A feature group uses a forbidden field (BR-03) | Remove that field from `FEATURE_SOURCES` |
| `ARTIFACT_INCOMPLETE` | 8 | `export` cannot find the run, or `validate_artifact` FAILs | Run `run` first; read the FAIL lines to see what is missing |
| `NO_POSITIVE_IN_TRAIN` | – | Supervised model but train has no positives (T2) | By design (SRS), not an error |
| `TORCH_UNAVAILABLE` | – | torch not installed | Install CPU torch (§1) or accept N/A |
| `TRAIN_FAILED:<Error>` | – | The model failed during training; other models keep running | Check the traceback in the log; temporarily disable with `enabled: false` |
| `INSUFFICIENT_SEQUENCE_LENGTH` | – | No val host has enough key history | Check the val data; disable sequence models |
| `TIMEOUT` (deviations) | – | Sequence model exceeded `timeout_minutes` | Best checkpoint used; raise the limit or run on Colab |
| `MemoryError` / Colab session crash | – | Full LMD-2023 feature matrix + models exceed RAM | High-RAM runtime; `seeds: [42]`; or `models.rf.enabled: false` |
| Additivity ≥ 1e-3 (log WARNING) | – | Unusual shap/xgboost versions | Check `manifest.xai.additivity_max_error`, install the right versions |
| ml-service scores differ from `predictions` | – | Different library versions, or `beth_flags` enabled | Install exactly `pipeline/requirements.txt`; keep `beth_flags: false`; regenerate artifacts made before the float32 change |

## 10. Fallbacks (record in `PRODUCT_STATUS.md` and the report)

- Out of time: `seeds: [42]` (n_seeds=1). `aggregate.n_seeds` records the real number of seeds, manifest.deviations says so.
- Failing/slow model: `models.<id>.enabled: false`. It becomes N/A `DISABLED_IN_CONFIG` and is removed from the ensemble grid.
- No torch/GPU: drop the sequence models (N/A) or train on Colab (§7).
- No LLM key: use the `template` (default); SHAP stays complete.
- "Too good" results (F1 ≥ 0.99 or AUC-ROC ≥ 0.999): check for leakage (`leakage_report.json`, dedup variant) before reporting. `tools/model_report.py` prints this warning automatically. A trial run on 1/5 of the real LMD-2023 gives T1 AUC-PR ≈ 1.0 for deeplog/lstm_sup/ensemble – likely because LMD attacks come in contiguous bursts (the `interleaved_blocks` split) and have a different timing rhythm; must be stated in the report, awaiting MAN-REV-005/006.

## 11. Tests

```bash
.venv/Scripts/python.exe -m pytest pipeline/tests/models tools/tests -q
.venv/Scripts/python.exe -m ruff check pipeline/models pipeline/xai pipeline/demo.py tools
```

Key tests: `test_no_forbidden_features`, `test_calibrate_does_not_read_test` (poisoning test data does not change τ/ECDF/weights), `test_runtime_matches_precomputed` (error < 1e-6), `test_batch_size_does_not_change_scores`, `test_zero_denominator_is_na`, `test_select_seed.py` (auto seed selection uses validation only), validate/verify on an artifact built from fixtures, and a check of the demo artifact if one exists in `artifacts/`.
