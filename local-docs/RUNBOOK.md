# Operations and demo runbook – EndpointAD Lab

Sources: SRS (FR-ING, FR-RPL, NFR-REL/AVL/SEC/OBS, Appendix I), Planning (MAN-EXP-006/007, MAN-SYS-004/005, MAN-DOC-004/005, Appendix C). Commands marked **(planned)** depend on code that does not exist yet – update them once implemented.

## 1. Start / stop

```bash
docker compose up -d --build          # start (NFR-AVL-001)
docker compose ps                     # db, ml, api, web must be healthy
docker compose logs -f api ml         # JSON logs with traceId (NFR-OBS-001)
docker compose down                   # stop (keeps the DB volume)
```

Health: `GET /actuator/health` (api) = UP; `GET /health` (ml, inside the Docker network); the dashboard shows the WebSocket connection state and the ML/LLM service status.

## 2. Importing an artifact (FR-ING-001, UC-05)

Fastest: `python scripts/import_artifact.py <run_id>.tar.gz` (or `scripts\ead.ps1 import <file>`) – checks SHA-256, extracts into `artifacts/`, runs `validate_artifact` + `verify_metrics`, imports and activates through the API.

Manual:
1. Put the folder `artifacts/<run_id>/` (and `<run_id>.tar.gz` + SHA-256) into the folder mounted at `/artifacts`.
2. Run `python tools/validate_artifact.py artifacts/<run_id>` → PASS.
3. Log in as ADMIN → `/admin` → Import artifact → choose `run_id` (calls `POST /api/v1/admin/imports`).
4. Follow the job status; on success the artifact is `active=true` and the ML Service reloads its models.
5. Check: `python tools/check_dashboard_consistency.py` (planned) matches the Model comparison page 100% (NFR-DAT-002).

Errors: `IMPORT_DUPLICATE` (409) → already imported, use "Activate" (`POST /admin/imports/{id}/activate`); `IMPORT_VERSION_MISMATCH` (422) → re-export the artifact with a pipeline that follows contract 1.0; failure midway → rolled back, the old artifact stays active.

Frozen results: only the team lead creates the `results-v1` tag after `make reproduce` + `validate_artifact.py` (MAN-EXP-006). A bug found after freezing → create `results-v2` with a note, **never overwrite**.

## 3. Main demo flow (CN.07.1; scenario chosen in MAN-EXP-007, `docs/demo_script.md`)

1. Log in as ANALYST. Pre-open tabs: Overview, Replay, Model comparison, ATT&CK.
2. **Replay**: `/replay` → scenario T1, speed 10× or 100×, ONLINE mode → Play. Seek to the chosen percentage that has a clear Critical alert.
3. **Attack injection**: pick a scenario from the library (e.g. T1003.001), pick a host → "Inject attack". Expect a new alert containing the technique within ≤ 5 seconds at 10× if detected; otherwise the event shows as "missed" (present honestly: one detected case, one missed case).
4. **Investigation**: Overview → Critical alert (≤ 3 clicks) → drawer: raw log, per-model scores, SHAP top-5, technique + MITRE link, LLM explanation (cached, reviewed in MAN-EXP-004) + faithfulness badge → Acknowledge/Close.
5. **Model comparison**: mean ± std table, ROC/PR, threshold slider.
6. **ATT&CK**: heatmap; Detected/Missed mode for T3 (leakage flag if any).
7. **Live log shooting** (UC-09): run the Log Sender:

```bash
python tools/log_sender.py --url http://localhost:8081/api/v1/ingest \
  --token "$INGEST_TOKEN" --track W --generate 300 --rate 20
# or: scripts\ead.ps1 send-logs
```

Batches ≤ 500 events, ≤ 2 MiB; resending the same batch creates no duplicates.

Replay limits: 1 running session per user, 2 per system; STOPPED/FINISHED sessions can no longer be controlled (create a new one); attack injection only on track W; only the test split is replayed.

## 4. Failure drills (NFR-REL-001, MAN-DOC-005)

| Situation | Action | Expected |
|---|---|---|
| ML Service down | During replay: `docker compose stop ml` | No page errors; alerts continue with score source `PRECOMPUTED`; the service icon shows an error |
| ML Service recovers | `docker compose start ml` | Score source returns to `ONLINE` within ≤ 30 seconds |
| No precomputed score | Ingest LIVE events while ml is stopped | `UNSCORED`, retried exactly once after 5 seconds; no alert created; UI shows "not scored" |
| Internet loss / LLM error | Disconnect the network | Everything works; top-50 explanations still shown from cache; new requests → `LLM_UNAVAILABLE`, SHAP still shown |
| LLM quota exhausted | – | `LLM_QUOTA_EXCEEDED` (429), Retry-After respected; cache used; switch to `LLM_FALLBACK_PROVIDER` if configured |
| WebSocket lost | Toggle the browser network | The client reconnects automatically (1–2–4–8…≤ 30 seconds) and reloads REST data |
| System fails during the demo | – | Use a second machine that already works; play the backup video (MAN-DOC-004) |

## 5. Checklist 60 minutes before the demo (Planning Appendix C.1)

- [ ] Demo machine plugged in; notifications, auto-updates and chat apps off.
- [ ] `docker compose ps`: db, ml, api, web healthy; artifact `results-v1` active.
- [ ] ANALYST logged in; tabs open: Overview, Replay, Model comparison, ATT&CK.
- [ ] Try one LLM explanation call; on network error → confirm the demo alert has a cached explanation.
- [ ] Check the projector: resolution, light/dark mode readable (hard to read → light mode).
- [ ] Backup video open; USB stick with the video and PDF.
- [ ] `log_sender.py` ready with sample data and the ingest token.

## 6. Pre-release / submission check (MAN-SYS-005 – signed by a human)

```bash
gitleaks detect --source . --verbose
git ls-files | grep -E '\.(env|parquet|evtx|pt|joblib)$' || echo "OK: clean"
grep -rI "<part of the LLM key>" web/dist/ && echo "KEY LEAKED" || echo "OK"
```

- No `.env`, raw-data `*.csv`, `*.evtx`, `*.parquet`, `*.pt` in Git.
- Screenshots/slides do not reveal tokens, keys or personal paths.
- Leak detected: revoke the key immediately, regenerate values (MAN-ACC-004), remove it from history, log the incident.

## 7. Reproducing experiments (NFR-REP-001)

```bash
make reproduce                                  # raw data → benchmark → models → artifact
python tools/verify_metrics.py artifacts/<run_id>
python tools/make_figures.py artifacts/<run_id>
python tools/model_report.py artifacts/<run_id>
```

Expected on another machine: classic-model metrics match to 4 digits; deep learning differs by ≤ 0.01 F1. `manifest.json` records the commit, data SHA-256, library versions, config and seeds.

## 8. Data retention (SRS 4.5) – automatic clean-up jobs

| Data | Kept for |
|---|---|
| LIVE events | 7 days |
| Upload data | 7 days or until the creator/ADMIN deletes it |
| Replay sessions | Auto-removed 2 hours after stopping |
| AuditLog | 30 days |
| Operational logs | 7 days |
| Artifacts | Whole project (immutable) |

## 9. Troubleshooting by error code

| Code / symptom | Common cause | Fix |
|---|---|---|
| `DATA_SOURCE_MISSING` | Missing file or checksum mismatch with `data/raw/CHECKSUMS.txt` | Re-download per `SETUP.md` §4; compare checksums with other members |
| `DATA_SCHEMA_MISMATCH` | Source columns differ from expectations | Look at the printed missing columns; check the dataset version |
| `CONFIG_INVALID` | YAML does not match the schema / missing `ANON_KEY` | Fix `configs/*.yaml` or `.env` |
| `SPLIT_INFEASIBLE` | Not enough positives in each split | Use `split_fallback: interleaved_blocks` (default) or let the team lead decide (MAN-REV-006) |
| `INJECTION_TECHNIQUE_SEEN` | A T3 technique also occurs in train/val | Remove it from the list, update TBD-03 |
| `FEATURE_FORBIDDEN` | The feature config contains a forbidden field | Fix the feature list |
| `ARTIFACT_INCOMPLETE` | DR-03 files missing | Rerun the missing step, then export |
| `MODEL_NOT_AVAILABLE` | Track has no model in the registry | Import an artifact for the right track |
| `ML_SERVICE_UNAVAILABLE` / all scores PRECOMPUTED | ml slower than 200 ms or down | `docker compose logs ml`; `ml-service/bench_predict.py` to check p95 |
| `AUTH_LOCKED` | 5 wrong passwords in 10 minutes | Wait 5 minutes or ADMIN unlocks |
| `REPLAY_INVALID_STATE` | Command in the wrong state / too many sessions | Stop the old session or create a new one |
| Dashboard differs from `metrics.json` | Wrong artifact imported / rounding | `check_dashboard_consistency.py`; check the active `run_id` |
| Ingest 413 | Batch > 500 or > 2 MiB | Split the batch |
