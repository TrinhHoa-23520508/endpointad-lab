# ML Service (FastAPI)

Internal scoring service, called only by `api` (contract: `docs/contracts/ML_SERVICE_CONTRACT.md`). The scoring core is `pipeline.models.runtime.TrackScorer`. The ML Service only wraps this class: it never re-implements ECDF, ensemble or SHAP (FR-ING-003). The service has no database access and publishes no port to the host in compose.

## Run locally

```bash
# from the repo root, with .venv ready (pip install -r pipeline/requirements.txt -r ml-service/requirements-dev.txt)
python -m pipeline.demo --out artifacts          # create the demo artifact (if missing)
cd ml-service
PYTHONPATH=..:. ARTIFACT_DIR=../artifacts uvicorn app.main:app --port 8000
```

PowerShell: `$env:PYTHONPATH="..;."; $env:ARTIFACT_DIR="..\artifacts"; uvicorn app.main:app --port 8000`

Docker: `docker compose build ml && docker compose up -d ml`. The build context is the repo root. The image uses `python:${PYTHON_VERSION}-slim`, 3.12 by default to match the Python used to train the artifact (`manifest.json` → `libs.python`). This deviates from the SRS (3.11) and was approved by the lead. The image installs the exact versions from `pipeline/requirements.txt` (scikit-learn, xgboost as `xgboost-cpu` with the same version number, torch 2.15.0 CPU) so pickles and `.pt` files load. If the artifact is retrained on 3.11: `docker compose build --build-arg PYTHON_VERSION=3.11 ml`.

## Environment variables

| Variable | Meaning |
|---|---|
| `ARTIFACT_DIR` | Directory containing several `<run_id>/` (compose: `/artifacts`, read-only) |
| `ACTIVE_RUN_ID` | Optional. If empty, the service picks the newest run_id (by name) with a valid `manifest.json` |
| `LLM_PROVIDER` / `LLM_MODEL` / `LLM_API_KEY` | Primary provider: `gemini` \| `groq` \| `openrouter`. Empty model → default |
| `LLM_FALLBACK_PROVIDER` / `LLM_FALLBACK_MODEL` / `LLM_FALLBACK_API_KEY` | Fallback provider, tried only when the primary fails |

Keys are read only from env (`.env`). Keys never appear in logs or responses. Without a key, `/explain` returns 503 `LLM_UNAVAILABLE`.

## Endpoints

| Method | Path | Description |
|---|---|---|
| GET | `/health` | `{status, run_id, artifact, tracks, llm{provider, configured}}`. Always 200, even without an artifact |
| POST | `/predict` | `{track, run_id?, events[≤500]}` → `{run_id, track, tau_ens, predictions[]}`. Errors: 400 `INPUT_INVALID`, 409 `RUN_MISMATCH`, 422 `MODEL_NOT_AVAILABLE` |
| POST | `/explain` | LLM explanation (prompt `v1` in Vietnamese, temperature 0.2, input ≤ 4,000 tokens, 20 s timeout). The result includes `faithfulness`. Errors: 503 `LLM_UNAVAILABLE`, 429 `LLM_QUOTA_EXCEEDED` (with `Retry-After`), 502 `LLM_OUTPUT_INVALID` (after 1 retry) |
| GET | `/models` | Registry, `loaded` per track, `contract_version`, `synthetic` |
| POST | `/reload` | `{run_id}`: fully loads, then swaps atomically. On error the service keeps the old one and returns 422 `ARTIFACT_INCOMPLETE` |

All errors have the shape `{code, status, message, details, traceId}`. The `X-Trace-Id` header is taken from the request and echoed in the response; if absent, the service generates one. Logs are JSON on stdout and never contain raw events, prompts or keys.

## Tests and benchmarks

```bash
python -m pytest ml-service/tests          # integration tests with a real artifact are skipped if artifacts/ is empty
ruff check ml-service && ruff format --check ml-service
python ml-service/bench_predict.py --batch 100 --runs 50              # in-process
python ml-service/bench_predict.py --url http://localhost:8000        # against a running service
```

Latest measurement: inside the container, over HTTP, track W/T1, artifact `20261129-1906-demo000`, whole stack running, `OMP_NUM_THREADS=2`.

| Batch | p50 | p95 |
|---|---|---|
| 20 | 111 ms | 145 ms |
| 50 | 127 ms | 159 ms |
| 100 | 149 ms | 177 ms |
| 500 | 355 ms | 411 ms |

Without a thread limit (defaults to the VM's 20 cores), batch 50 has p95 ≈ 274 ms, so the image sets `OMP_NUM_THREADS`/`MKL_NUM_THREADS`/`OPENBLAS_NUM_THREADS=2`. These can be overridden via env. Score-parity check inside the image:
`docker run --rm -v ./artifacts:/artifacts:ro -v ./ml-service/tests:/srv/ml-service/tests:ro endpointad-ml python tests/parity_check.py`
