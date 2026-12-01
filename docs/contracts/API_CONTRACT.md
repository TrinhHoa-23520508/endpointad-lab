# REST + STOMP contract of the business API (fixed for the MVP) – web ↔ api

Adds detail to `local-docs/FRONTEND_BACKEND_MAPPING.md` (which lists endpoints, roles and FRs). This file fixes the **JSON shapes**. Any change → edit this file + notify the teams.

## 0. Conventions (resolving PRODUCT_STATUS §9)

- Prefix `/api/v1`. REST DTOs use **camelCase**. Only the raw event object `endpoint_event` (ingest body, `GET /events/{uid}`) stays **snake_case** as in SRS DR-01 (§9 #3 – assumption).
- Ports: `web` (nginx) **8080** published to the host, proxies `/api`, `/ws`, `/v3/api-docs`, `/swagger-ui` to `api:8081`; `api` publishes **8081** (for the Log Sender/Swagger); `ml:8000` internal only (§9 #2 – assumption).
- `event_uid` for LIVE (§9 #1 – assumption): if the client sends `event_uid` (64 hex) it is used; otherwise `sha256("live|" + host_id + "|" + ts(ISO ms UTC) + "|" + event_code + "|" + (process_name||"") + "|" + (command_line||""))`. Upload: `sha256("upload|" + jobId + "|" + rowNumber)`. Replay: keeps the artifact's original `event_uid`; injected events: `sha256("inject|" + sessionId + "|" + attackScenarioId + "|" + injectSeq + "|" + index)`.
- Times are ISO 8601 UTC `…Z`. Spring paging: `?page=0&size=20&sort=lastTs,desc` → `{ "content": [...], "page": 0, "size": 20, "totalElements": 0, "totalPages": 0 }`.
- Errors (Problem Details, `Content-Type: application/problem+json`): `{ "code": "INPUT_INVALID", "status": 400, "message": "…", "details": [{"field":"…","reason":"…"}], "traceId": "…" }`.
- Authentication: header `Authorization: Bearer <accessToken>`; refresh token in the HttpOnly cookie `refresh_token` (Path `/api/v1/auth`, SameSite=Strict, 24 h).
- Query parameter `scenario` ∈ `T1|T2|T3|LIVE|UPLOAD-<jobId>|ALL` (default `T1`). `from`, `to` ISO; missing → everything.

## 1. Auth

- `POST /auth/login` `{username, password}` → `200 {accessToken, expiresIn: 3600, user: {id, username, role}}` + Set-Cookie refresh. Errors 401 `AUTH_INVALID_CREDENTIALS`, 423 `AUTH_LOCKED`.
- `POST /auth/refresh` (cookie) → `200 {accessToken, expiresIn, user}`; 401 `AUTH_TOKEN_EXPIRED`.
- `POST /auth/logout` → 204 (idempotent).
- `GET /auth/me` → `{id, username, role}`. `role` ∈ `ADMIN|ANALYST|VIEWER`.

## 2. Overview

- `GET /overview?scenario&from&to` →
```json
{ "scenario": "T1", "runId": "…", "synthetic": true,
  "kpi": { "totalEvents": 0, "anomalies": 0, "anomalyRate": 0.0, "openAlerts": 0, "criticalAlerts": 0, "hosts": 0,
           "scoreSources": { "ONLINE": 0, "PRECOMPUTED": 0, "UNSCORED": 0 } },
  "severityCounts": { "LOW": 0, "MEDIUM": 0, "HIGH": 0, "CRITICAL": 0 },
  "topHosts": [ { "hostId": "h_…", "alerts": 0, "riskScore": 0.0 } ],
  "topTechniques": [ { "techniqueId": "T1003.001", "name": "…", "tactic": "…", "count": 0 } ],
  "latestAlerts": [ AlertSummary ] }
```
- `GET /timeline?scenario&from&to&bucket=auto|1m|5m|1h|1d` → `{ "bucket": "5m", "points": [ { "ts": "…", "events": 0, "anomalies": 0, "alerts": 0 } ] }` (≤ 500 points).

## 3. Alerts

`AlertSummary`:
```json
{ "id": "uuid", "scenario": "T1", "hostId": "h_…", "firstTs": "…", "lastTs": "…", "eventCount": 3,
  "maxScore": 0.97, "severity": "CRITICAL", "status": "NEW", "scoreSource": "ONLINE",
  "topModel": "xgb", "injected": false, "note": null,
  "techniques": [ { "techniqueId": "T1003.001", "name": "LSASS Memory", "tactic": "Credential Access",
                    "confidence": "HIGH", "source": "injected", "url": "https://attack.mitre.org/techniques/T1003/001/" } ] }
```
- `GET /alerts?scenario&from&to&host&severity=HIGH,CRITICAL&status=NEW&technique&topModel&scoreSource&q&page&size&sort=lastTs|maxScore,(asc|desc)` → Page<AlertSummary>.
- `GET /alerts/{id}` → AlertSummary +
```json
{ "events": [ EventView ], "modelScores": [ { "eventUid": "…", "scores": { "xgb": 0.98, "ensemble": 0.97 } } ],
  "shapTop5": [ { "feature": "…", "labelVi": "…", "value": 1.0, "contribution": 0.31 } ],
  "explanationStatus": "OK|N/A",
  "llm": null | { "summary": "…", "reasons": [], "suggestedActions": [], "citedFeatures": [], "faithfulness": 0.8,
                  "lowFaithfulness": false, "promptVersion": "v1", "llmModel": "…", "cached": true, "createdAt": "…" },
  "history": [ { "ts": "…", "actor": "analyst", "from": "NEW", "to": "ACKNOWLEDGED", "note": null } ],
  "tauEns": 0.95 }
```
- `EventView` (snake_case DR-01 fields + scores): `{ "event_uid", "ts", "host_id", "os_family", "log_channel", "event_category", "event_code", "user", "process_name", "parent_process_name", "command_line", "target", "outcome", "num_args", "raw_message", "scenario", "label_source", "score_status", "ensemble", "is_anomaly", "score_source" }` (`label` is not returned for LIVE/UPLOAD; for T1–T3 `label` and `attack_technique` are returned for comparison).
- `PATCH /alerts/{id}/status` `{status: ACKNOWLEDGED|RESOLVED|FALSE_POSITIVE, note?}` → AlertSummary. 409 `ALERT_INVALID_STATE`; FALSE_POSITIVE without a note → 400 `INPUT_INVALID`.
- `POST /alerts/status:batch` `{ids: [≤100], status, note?}` → `{updated: [id], failed: [{id, code}]}`.
- `GET /alerts/export.csv?<same filters as /alerts>` → `text/csv` (BOM), `Content-Disposition: attachment; filename="alerts_T1_202611291400.csv"`; 413 `EXPORT_TOO_LARGE`.
- `POST /alerts/{id}/explanations/llm` `{force?: false}` → `200 llm` (as above); errors 503/429/502 per SRS.
- `GET /events/{uid}` → EventView + `predictions: [{modelId, scoreRaw, scoreNorm, isAnomaly, scoreSource}]`, `attackCandidates: [...]`.
- `GET /events/{uid}/context` → `{ before: [EventView ≤10], event: EventView, after: [EventView ≤10] }`.

## 4. Hosts

- `GET /hosts?scenario&from&to&page&size&sort=riskScore,desc` → Page<`{hostId, osFamily, events, anomalies, alerts, openAlerts, maxSeverity, riskScore, lastSeen}`>; `riskScore` = max ensemble in the range (assumption).
- `GET /hosts/{id}/timeline?scenario&from&to` → `{ hostId, points: [ {ts, eventUid, ensemble, isAnomaly, eventCode, processName} ] (≤5,000, all anomalies kept), alerts: [AlertSummary] }`.

## 5. Model comparison

- `GET /models` → `{ runId, contractVersion, synthetic, importedAt, models: [ {modelId, track, family, supervised, tau, policy, status, reason, weights?} ] }`.
- `GET /metrics?scenario=T1&variant=full|dedup` → `{ scenario, variant, policy, metricNames: [...], rows: [ { modelId, nSeeds, status, reason, metrics: { f1: {mean, std, status: "OK"|"N/A", reason?} } } ], perTechnique: [...] (T3) }`.
- `GET /curves?scenario=T1&models=xgb,iforest&type=roc|pr` → `{ series: [ { modelId, type, points: [[x,y],…] } ] }` (roc: [fpr,tpr]; pr: [recall,precision]).
- `GET /confusion-grid?scenario=T1&model=ensemble` → `{ modelId, tau, rows: [ {threshold, tp, fp, tn, fn, precision, recall, f1, fpr} ] }` (101 rows).
- `GET /ablation` → contents of `ablation.json`.

## 6. ATT&CK

- `GET /attack/heatmap?mode=count|coverage&scenario&from&to` →
```json
{ "mode": "count", "tactics": ["Initial Access", "…"],
  "cells": [ { "tactic": "Credential Access", "techniqueId": "T1003.001", "name": "LSASS Memory", "count": 12,
               "detected": 9, "missed": 3, "recall": 0.75, "leakageFlag": false, "url": "…" } ] }
```
`coverage` is only meaningful for T3 (from `per_technique` + injected events); other scenarios return empty cells + `"note": "T3 only"`.

## 7. Replay

`ReplaySession`: `{ id, owner, scenario, track, speed, scoringMode: ONLINE|PRECOMPUTED, state: READY|PLAYING|PAUSED|STOPPED|FINISHED, cursor, total, progress (0–1), simTime, createdAt, injections: [ {attackScenarioId, techniqueId, targetHostId, simTime, eventUids: []} ] }`.

- `POST /replay/sessions` `{scenario, speed, scoringMode}` → 201 ReplaySession. `GET /replay/sessions` (own sessions; ADMIN sees all); `GET /replay/sessions/{id}`.
- `POST /replay/sessions/{id}/play|pause|stop` → ReplaySession; `/seek` `{seekPercent}`; `/speed` `{speed}`; `/inject` `{attackScenarioId, targetHostId}` → ReplaySession.
- `GET /replay/attack-library` → `[ {attackScenarioId, techniqueId, name, tactic, descriptionVi, eventCount} ]`.
- `GET /replay/hosts?scenario=T1` → `["h_…"]` (test hosts to pick as injection target).

## 8. Upload

`UploadJob`: `{ id, owner, fileName, track, state: VALIDATING|QUEUED|RUNNING|COMPLETED|FAILED|REJECTED, totalRows, validRows, invalidRows, processedRows, progress, scenario: "UPLOAD-<id>", errors: [ {row, field, reason} ] (first ≤ 100), unknownColumns: [], reason, createdAt, finishedAt }`.
- `POST /uploads` multipart `file` + `track` (W|L) → 201 UploadJob; 413 `UPLOAD_TOO_LARGE`; 422 `UPLOAD_SCHEMA_INVALID`.
- `GET /uploads` → `[UploadJob]`; `GET /uploads/{id}`; `DELETE /uploads/{id}` → 204 / 409 `JOB_INVALID_STATE`.

## 9. Benchmark

`GET /benchmark/stats` → `bench_stats.json`; `GET /benchmark/datasheet` → `{markdown}`; `GET /benchmark/leakage` → `leakage_report.json`; `GET /benchmark/split` → `split_report.json`.

## 10. Administration / settings / system

- `GET /admin/users` → `[ {id, username, role, enabled, locked, lockedUntil, createdAt} ]`; `POST /admin/users` `{username, password, role}`; `PATCH /admin/users/{id}` `{role?, enabled?, password?, unlock?: true}`.
- `GET /admin/imports` → `[ {id, runId, sha256, contractVersion, status: PENDING|RUNNING|SUCCEEDED|FAILED, active, counts: {events, predictions, …}, error, createdAt, finishedAt} ]`; `GET /admin/imports/available` → `[ {runId, path, contractVersion, synthetic, alreadyImported} ]` (scans `/artifacts`); `POST /admin/imports` `{runId}` → 202 ArtifactImport; `POST /admin/imports/{id}/activate`.
- `GET /admin/audit?actor&action&from&to&page&size` → Page<`{id, ts, actor, action, target, before, after, ip, traceId}`>.
- `GET /settings` → `{ b1: 0.25, b2: 0.5, b3: 0.75, groupingWindowSeconds: 60, updatedAt, updatedBy }`; `PUT /settings` (ADMIN) – 0<b1<b2<b3<1, 10–600.
- `GET /system/status` (VIEWER+) → `{ ml: {status: UP|DOWN, runId, latencyMs}, llm: {configured, provider}, activeRunId, synthetic, serverTime }`.

## 11. Ingest (INGEST)

`POST /ingest`, header `X-Ingest-Token`, body `{track, events: [endpoint_event snake_case]}` → 202 `{accepted, rejected: [{index, reason}], event_uids: []}` (kept in snake_case as in the SRS).

## 12. STOMP (`/ws`, no SockJS; plain WebSocket, simple broker)

CONNECT header `Authorization: Bearer <token>`. Payloads in camelCase:
- `/topic/events`: `{ "batch": [ { eventUid, ts, hostId, scenario, ensemble, isAnomaly, scoreSource, scoreStatus } ] }` (batched, ≤ 4 times/second).
- `/topic/alerts`: `{ "type": "CREATED|UPDATED", "alert": AlertSummary }`.
- `/topic/replay/{sessionId}`: `{ "session": ReplaySession, "latencyMs": 12, "missedInjected": ["eventUid"] }`.
- `/topic/uploads/{jobId}`: UploadJob.
