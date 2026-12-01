# ML Service contract (Table 82) – internal, called only by `api`

Base URL: `ML_SERVICE_URL` (default `http://ml:8000`). JSON in snake_case. The `X-Trace-Id` header is propagated and logged. The port is not published to the host in compose (local dev may use `--port 8000`).

Startup: reads `ARTIFACT_DIR` (a directory holding several `<run_id>/`) + `ACTIVE_RUN_ID` (optional). If not set, it picks the newest run_id (sorted by name) that has a valid `manifest.json`. No artifact → the service still runs, `/health` reports `"artifact": null`, and `/predict` returns 422 `MODEL_NOT_AVAILABLE`.

## 1. `GET /health`
`200 {"status":"UP","run_id":"…|null","tracks":["W","L"],"llm":{"provider":"gemini","configured":true}}`

## 2. `POST /predict`
Request:
```json
{ "track": "W", "run_id": "optional – if different from the active one → 409 RUN_MISMATCH",
  "events": [ { "event_uid": "…", "ts": "2026-11-20T09:14:03.120Z", "host_id": "h_…", "os_family": "windows",
                "log_channel": "sysmon", "event_code": "1", "event_category": "process", "user": "u_…",
                "process_name": "powershell.exe", "parent_process_name": "winword.exe",
                "command_line": "…", "target": null, "outcome": null, "num_args": 5 } ] }
```
Response 200:
```json
{ "run_id": "…", "track": "W", "tau_ens": 0.95,
  "predictions": [ { "event_uid": "…",
      "scores": { "iforest": 0.81, "pca": 0.40, "rf": 0.99, "xgb": 0.98 },
      "raw_scores": { "iforest": 0.12, "pca": 3.4, "rf": 0.97, "xgb": 0.96 },
      "ensemble": 0.97, "is_anomaly": true,
      "models_used": ["iforest","pca","rf","xgb"],
      "shap_top5": [ { "feature": "cmd_tfidf_enc", "label_vi": "…", "value": 1.0, "contribution": 0.31 } ],
      "explanation_status": "OK",
      "attack_candidates": [ { "technique_id": "T1003.001", "name": "LSASS Memory", "tactic": "Credential Access", "confidence": "LOW", "source": "rule" } ] } ] }
```
- `shap_top5` only when `is_anomaly`; otherwise `[]`. No explainer → `explanation_status: "N/A"`.
- Sequence models (if present in the artifact): in-memory buffer of 50 keys per host; not enough history → excluded from `models_used` and the weights are renormalized.
- Errors: track without models → 422 `{code:"MODEL_NOT_AVAILABLE"}`; invalid body → 400 `INPUT_INVALID`. Batch ≤ 500. Target p95 < 200 ms for 100 events.

## 3. `POST /explain`
Request:
```json
{ "alert": { "id": "uuid", "scenario": "T1", "host_id": "h_…", "severity": "CRITICAL", "max_score": 0.97, "first_ts": "…", "last_ts": "…", "event_count": 3 },
  "events": [ { …anonymized endpoint_event, without raw_message… } ],
  "shap": [ { "feature": "…", "label_vi": "…", "value": 1.0, "contribution": 0.3 } ],
  "candidates": [ { "technique_id": "…", "name": "…", "tactic": "…", "confidence": "LOW" } ] }
```
Response 200:
```json
{ "llm_text": { "summary": "≤120 words", "reasons": [], "suggested_actions": [], "cited_features": [] },
  "faithfulness": 0.8, "prompt_version": "v1", "llm_model": "…", "tokens": 812, "latency_ms": 2400 }
```
Errors: 503 `LLM_UNAVAILABLE` (no key configured / network error / > 20 s); 429 `LLM_QUOTA_EXCEEDED` (+ `Retry-After` header); 502 `LLM_OUTPUT_INVALID` (after 1 retry). temperature 0.2; input ≤ 4,000 tokens. Provider order: `LLM_PROVIDER`, then `LLM_FALLBACK_PROVIDER`. Keys never appear in logs or responses.

## 4. `GET /models`
`200 {"run_id":"…","contract_version":"1.0","synthetic":true,"registry":[…model_registry.json…],"loaded":{"W":["iforest","pca","rf","xgb"],"L":["iforest","pca"]}}`

## 5. `POST /reload`
Body `{"run_id":"…"}` → loads that artifact (from `ARTIFACT_DIR/<run_id>`) and swaps it in atomically; on error the old one is kept and 422 `{code:"ARTIFACT_INCOMPLETE"}` is returned. The API calls this after importing/activating an artifact.

## Error format
`{"code":"…","status":422,"message":"…","details":[],"traceId":"…"}`
