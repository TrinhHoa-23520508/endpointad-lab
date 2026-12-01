# Frontend ↔ Backend ↔ ML Service mapping

Sources: SRS sections 5.1 (Table 80), 5.3 (Tables 81–83), 3.17 (Table 72), 3.18, 4.x. The exact JSON shapes are fixed in `docs/contracts/API_CONTRACT.md` and `docs/contracts/ML_SERVICE_CONTRACT.md`; the formal contract will be `docs/openapi.yaml` (MAN-SYS-001). When adding/changing an endpoint, update all of them in the same change.

General REST conventions: prefix `/api/v1`; JSON UTF-8; ISO 8601 UTC times; paging `?page=0&size=20&sort=ts,desc` (size ∈ {20, 50, 100}); OpenAPI at `/v3/api-docs`, Swagger UI `/swagger-ui.html`; Problem Details errors `{code, status, message, details[{field, reason}], traceId}`. Roles: `VIEWER+` = VIEWER, ANALYST, ADMIN; `ANALYST+` = ANALYST, ADMIN.

> JSON field naming: `endpoint_event` data fields stay snake_case as in the SRS; other DTOs are camelCase (PRODUCT_STATUS §9 #3).

## 1. Page → API → Topic

| Page (path) | Viewing role | Main elements | REST | STOMP | FR |
|---|---|---|---|---|---|
| Login `/login` | Guest | Form, generic error message | `POST /auth/login`, `GET /auth/me` | – | AUT-001 |
| Overview `/` | VIEWER+ | KPIs, timeline with brush, severity donut, top-5 hosts, top-5 techniques, 10 latest alerts | `GET /overview`, `GET /timeline` | `/topic/events`, `/topic/alerts` | OVR-001..003 |
| Alerts `/alerts` (+`?alertId=`) | VIEWER+ (triage, export, LLM: ANALYST+) | Filter/search/paged table; drawer: raw log, per-model scores, SHAP, ATT&CK, LLM, ±10 context; triage; CSV export | `GET /alerts`, `GET /alerts/{id}`, `GET /events/{uid}`, `GET /events/{uid}/context`, `PATCH /alerts/{id}/status`, `POST /alerts/status:batch`, `POST /alerts/{id}/explanations/llm`, `GET /alerts/export.csv` | `/topic/alerts` | ALT-001..004, XAI-001..004 |
| Hosts `/hosts`, `/hosts/:id` | VIEWER+ | Host table + risk score; per-host timeline scatter + alert list | `GET /hosts`, `GET /hosts/{id}/timeline` | – | HST-001..002 |
| Model comparison `/models` | VIEWER+ | mean ± std table, overlaid ROC/PR, confusion matrix, threshold slider, protocol notes | `GET /models`, `GET /metrics`, `GET /curves`, `GET /confusion-grid` | – | CMP-001..003 |
| ATT&CK `/attack` | VIEWER+ | Tactic × technique heatmap, count / Detected-Missed modes, links to Alerts | `GET /attack/heatmap?mode=count\|coverage` | – | ATK-001..002 |
| Replay `/replay` | ANALYST+ | Choose scenario/speed/mode; Play/Pause/Stop/Seek; progress; attack library; Inject attack button; live event chart; alert toasts | `POST /replay/sessions`, `POST /replay/sessions/{id}/play\|pause\|stop\|seek\|speed\|inject`, `GET /replay/attack-library` | `/topic/replay/{sessionId}`, `/topic/events`, `/topic/alerts` | RPL-001..003, ING-006 |
| Upload `/upload` | ANALYST+ | Drag-and-drop file, per-row errors, job list, progress | `POST /uploads`, `GET /uploads`, `GET /uploads/{id}`, `DELETE /uploads/{id}` | `/topic/uploads/{jobId}` | UPL-001..003 |
| Benchmark `/benchmark` | VIEWER+ | Source/split statistics, datasheet, leakage verdict | `GET /benchmark/stats`, `GET /benchmark/datasheet`, `GET /benchmark/leakage` | – | BEN-001..002 |
| Admin `/admin` | ADMIN | Accounts, artifact import, severity settings, audit log | `/admin/users[/{id}]`, `/admin/imports[/{id}]`, `POST /admin/imports/{id}/activate`, `GET/PUT /settings`, `GET /admin/audit` | – | AUT-004, ING-001, SET-001 |
| About `/about` | VIEWER+ | Explains scores, severity, thresholds, metrics, limits of injected data | (static or `GET /settings`, `GET /models`) | – | SRS 2.6 |

Top bar on every page: scenario selector (T1/T2/T3/LIVE/UPLOAD-*), time range, WebSocket connection state, ML/LLM service state, account.

## 2. REST contract of the business API (Table 81)

Paths below omit the `/api/v1` prefix.

| Method | Path | Role | FR | Notes |
|---|---|---|---|---|
| POST | `/auth/login` | Guest | AUT-001 | → access token (JWT 60 minutes) + HttpOnly refresh cookie 24 hours + role |
| POST | `/auth/logout` | Any role | AUT-002 | Revokes the refresh token; idempotent; 204 |
| POST | `/auth/refresh` | Any role (cookie) | AUT-002 | |
| GET | `/auth/me` | Any role | AUT-001 | |
| GET, POST, PATCH | `/admin/users[/{id}]` | ADMIN | AUT-004 | Create, assign role, lock/unlock, reset password; no self-lock, cannot delete the last ADMIN |
| POST, GET | `/admin/imports[/{id}]` | ADMIN | ING-001 | Artifact import job from `/artifacts/<run_id>`; idempotent by SHA-256 |
| POST | `/admin/imports/{id}/activate` | ADMIN | ING-001 | Re-activate an imported version |
| POST | `/ingest` | INGEST (`X-Ingest-Token`) | ING-002 | 202 `{accepted, rejected[], event_uids[]}` |
| GET | `/overview` | VIEWER+ | OVR-001, 003 | Parameters `scenario, from, to` |
| GET | `/timeline` | VIEWER+ | OVR-002 | `scenario, from, to, bucket` (≤ 500 points) |
| GET | `/alerts` | VIEWER+ | ALT-001 | Filters: scenario, from, to, host, severity, status, technique, topModel, scoreSource, q (≤ 200 characters); paging; sort by time/score |
| GET | `/alerts/{id}` | VIEWER+ | ALT-002 | Details + member events + per-model scores + SHAP + techniques + LLM |
| GET | `/alerts/export.csv` | ANALYST+ | ALT-004 | By filter; ≤ 100,000 rows |
| PATCH | `/alerts/{id}/status` | ANALYST+ | ALT-003 | `{status, note?}` |
| POST | `/alerts/status:batch` | ANALYST+ | ALT-003 | ≤ 100 alerts |
| POST | `/alerts/{id}/explanations/llm` | ANALYST+ | XAI-003 | Cache or call ML `/explain`; ≤ 10 new calls/minute/user |
| GET | `/events/{uid}` | VIEWER+ | ALT-002 | |
| GET | `/events/{uid}/context` | VIEWER+ | ALT-002 | 10 events before and after on the same host |
| GET | `/hosts` | VIEWER+ | HST-001 | |
| GET | `/hosts/{id}/timeline` | VIEWER+ | HST-002 | ≤ 5,000 points, every anomalous point kept |
| GET | `/models` | VIEWER+ | CMP-001, NFR-MNT-001 | From the active artifact's `model_registry.json` |
| GET | `/metrics` | VIEWER+ | CMP-001 | `scenario, variant` (full/dedup) |
| GET | `/curves` | VIEWER+ | CMP-002 | `scenario, models[]` |
| GET | `/confusion-grid` | VIEWER+ | CMP-003 | `scenario, model` → 101 thresholds |
| GET | `/attack/heatmap` | VIEWER+ | ATK-001..002 | `mode=count\|coverage`, `scenario, from, to` |
| POST | `/replay/sessions` | ANALYST+ | RPL-001, 003 | `{scenario, speed, scoringMode}` |
| POST | `/replay/sessions/{id}/play\|pause\|stop\|seek\|speed\|inject` | ANALYST+ | RPL-001..002 | seek `{seekPercent}`; speed `{speed}`; inject `{attackScenarioId, targetHostId}` |
| GET | `/replay/attack-library` | ANALYST+ | RPL-002 | From `attack_library.json` |
| POST, GET, DELETE | `/uploads[/{id}]` | ANALYST+ (own jobs; ADMIN all jobs) | UPL-001..003 | multipart CSV + track |
| GET | `/benchmark/stats` | VIEWER+ | BEN-001 | `bench_stats.json` |
| GET | `/benchmark/datasheet` | VIEWER+ | BEN-002 | `datasheet.md` (rendered sanitized in the FE) |
| GET | `/benchmark/leakage` | VIEWER+ | BEN-002 | `leakage_report.json` |
| GET | `/settings` | VIEWER+ | SET-001 | |
| PUT | `/settings` | ADMIN | SET-001 | `{b1, b2, b3, groupingWindowSeconds}` |
| GET | `/admin/audit` | ADMIN | Table 72 | Paged, filter by actor/action/time (endpoint name not given in the SRS – assumption) |
| GET | `/system/status` | VIEWER+ | NFR-OBS-001 | ML/LLM state, active run_id |
| GET | `/actuator/health` | Guest | NFR-AVL-001, OBS-001 | No `/api/v1` prefix |

## 3. Main payloads

### Ingest (FR-ING-002, SRS example)

```http
POST /api/v1/ingest
X-Ingest-Token: <token>

{ "track": "W",
  "events": [ { "ts": "2026-11-20T09:14:03.120Z", "host_id": "h_a91f02c4",
    "os_family": "windows", "log_channel": "sysmon", "event_code": "1",
    "event_category": "process", "user": "u_7c2e11aa",
    "process_name": "powershell.exe", "parent_process_name": "winword.exe",
    "command_line": "powershell -nop -w hidden -enc JAB...", "num_args": 5 } ] }

-> 202 { "accepted": 1, "rejected": [], "event_uids": ["3b9d..."] }
```

Limits: 1–500 events, ≤ 2 MiB (exceeded → 413 `PAYLOAD_TOO_LARGE`); `ts` at most 24 hours in the future; wrong schema → `rejected[{index, reason}]`; wrong token → 401.

### Alert (DTO, fields per SRS 4.1/4.2/4.9)

```json
{ "id": "uuid", "scenario": "T1", "hostId": "h_a91f02c4",
  "firstTs": "...Z", "lastTs": "...Z", "eventCount": 3, "maxScore": 0.97,
  "severity": "CRITICAL", "status": "NEW", "scoreSource": "ONLINE",
  "techniques": [ { "techniqueId": "T1003.001", "name": "LSASS Memory",
                    "tactic": "Credential Access", "confidence": "HIGH", "source": "injected" } ],
  "injected": false, "note": null }
```

### Alert details – explanation part

```json
{ "shapTop5": [ { "feature": "...", "labelVi": "...", "value": 1.0, "contribution": 0.31 } ],
  "explanationStatus": "OK",
  "llm": { "summary": "...", "reasons": [], "suggestedActions": [], "citedFeatures": [],
           "faithfulness": 0.8, "promptVersion": "v1", "llmModel": "...", "cached": true } }
```

`explanationStatus = "N/A"` when the track has no explainer model; faithfulness < 0.6 → the FE shows a "explanation may not be faithful" label.

### Metrics (source `metrics.json`)

```json
{ "scenario": "T1", "variant": "full", "thresholdPolicy": "P1",
  "rows": [ { "modelId": "xgb", "nSeeds": 3,
              "metrics": { "f1": { "mean": 0.81, "std": 0.01, "status": "OK" },
                           "precision": { "status": "N/A", "reason": "NO_POSITIVE_IN_TRAIN" } } } ] }
```

### CSV export (FR-ALT-004, section 4.9)

Name `alerts_<scenario>_<yyyyMMddHHmm>.csv`, UTF-8 with BOM. Columns: `alert_id, scenario, host_id, first_ts, last_ts, event_count, max_score, severity, status, techniques, score_source, note`. Cells starting with `=`, `+`, `-`, `@` → prefixed with `'`.

### CSV upload (DR-02)

Required: `ts, host_id, os_family, log_channel, event_code`. Recommended: `event_category, user, process_name, parent_process_name, command_line, target, num_args`. `label` only for comparison. ≤ 50 MiB, ≤ 200,000 rows.

## 4. STOMP/WebSocket channels (endpoint `/ws`, Table 83)

Authentication: access token in the CONNECT frame. On disconnect the client backs off 1–2–4–8 seconds (≤ 30) and then reloads via REST.

| Channel | Content | Frequency | FR |
|---|---|---|---|
| `/topic/events` | Batches of scored events: `event_uid, ts, host_id, ensemble, is_anomaly, score_source` | ≤ 4 times/second | ING-006 |
| `/topic/alerts` | New/updated alerts: `id, severity, status, host_id, techniques` | On change | ING-005, ALT-003 |
| `/topic/replay/{sessionId}` | Session state, cursor, simulated time, processing latency | On change / periodically | RPL-001 |
| `/topic/uploads/{jobId}` | Job state and progress | At least every 2 seconds while running | UPL-002 |

Target: a new alert appears on Overview and Alerts within ≤ 2 seconds (p95) of receiving the event.

## 5. Internal ML Service contract (Table 82)

Called only by `api`, over the Docker network (`ML_SERVICE_URL=http://ml:8000`). Timeouts: `/predict` 200 ms for the realtime path (`ML_TIMEOUT_MS=200`, chunks of ≤ 100 events), 10 s for uploads/the sweeper (`ML_BATCH_TIMEOUT_MS`), `/explain` 25 seconds. `traceId` passed via header.

| Method | Path | In → out | FR |
|---|---|---|---|
| POST | `/predict` | `{track, events[]}` → `{predictions[]: {event_uid, scores{model: norm}, ensemble, is_anomaly, shap_top5, attack_candidates}}` | ING-003, XAI-001..002 |
| POST | `/explain` | `{alert, events, shap, candidates}` → `{llm_text, faithfulness, tokens, latency_ms}` | XAI-003..004 |
| GET | `/models` | Loaded registry, artifact version, state | ING-003 |
| POST | `/reload` | `{run_id}` → loads a new artifact atomically | ING-001 |
| GET | `/health` | Health | NFR-OBS-001 |

ML error/timeout → the API uses the precomputed score (`PRECOMPUTED`) or `UNSCORED` + one retry after 5 seconds (FR-ING-004). After importing/activating an artifact the API calls `/reload` on the ML Service (UC-05).

## 6. Error codes per page (so the FE displays them correctly)

| Page | Codes to handle |
|---|---|
| Login | `AUTH_INVALID_CREDENTIALS` (generic message), `AUTH_LOCKED` |
| Every page | 401 `AUTH_TOKEN_EXPIRED` → `/login`; 403 `ACCESS_DENIED`; `INPUT_INVALID` (keep the previous filter) |
| Alerts | `NOT_FOUND`, `ALERT_INVALID_STATE`, `EXPORT_TOO_LARGE`, `LLM_UNAVAILABLE`, `LLM_QUOTA_EXCEEDED` (respect Retry-After), `LLM_OUTPUT_INVALID` |
| Replay | `REPLAY_INVALID_STATE`, `REPLAY_INJECT_UNSUPPORTED`, `REPLAY_SOURCE_FORBIDDEN` |
| Upload | `UPLOAD_TOO_LARGE`, `UPLOAD_SCHEMA_INVALID`, `JOB_INVALID_STATE` |
| Admin | `IMPORT_DUPLICATE`, `IMPORT_VERSION_MISMATCH`, `INPUT_INVALID` |
| Data states (not errors) | N/A + reason, `TIMEOUT`, `UNSCORED`, `PRECOMPUTED` → icon with a tooltip |
