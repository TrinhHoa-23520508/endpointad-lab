# Hợp đồng ML Service (Bảng 82) – nội bộ, chỉ `api` gọi

Base URL: `ML_SERVICE_URL` (mặc định `http://ml:8000`). JSON snake_case. Header `X-Trace-Id` được truyền và ghi log. Không công bố cổng ra máy chủ trong compose (dev local cho phép `--port 8000`).

Khởi động: đọc `ARTIFACT_DIR` (thư mục chứa nhiều `<run_id>/`) + `ACTIVE_RUN_ID` (tùy chọn). Nếu không chỉ định: chọn run_id mới nhất (sắp xếp tên) có `manifest.json` hợp lệ. Không có artifact → vẫn chạy, `/health` báo `"artifact": null`, `/predict` trả 422 `MODEL_NOT_AVAILABLE`.

## 1. `GET /health`
`200 {"status":"UP","run_id":"…|null","tracks":["W","L"],"llm":{"provider":"gemini","configured":true}}`

## 2. `POST /predict`
Request:
```json
{ "track": "W", "run_id": "optional – nếu khác active → 409 RUN_MISMATCH",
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
- `shap_top5` chỉ khi `is_anomaly`; ngược lại `[]`. Không có explainer → `explanation_status: "N/A"`.
- Mô hình chuỗi (nếu có trong artifact): bộ đệm 50 key theo host trong bộ nhớ; chưa đủ → loại khỏi `models_used` và chuẩn hóa lại trọng số.
- Lỗi: track không có mô hình → 422 `{code:"MODEL_NOT_AVAILABLE"}`; body sai → 400 `INPUT_INVALID`. Lô ≤ 500. Mục tiêu p95 < 200 ms cho 100 sự kiện.

## 3. `POST /explain`
Request:
```json
{ "alert": { "id": "uuid", "scenario": "T1", "host_id": "h_…", "severity": "CRITICAL", "max_score": 0.97, "first_ts": "…", "last_ts": "…", "event_count": 3 },
  "events": [ { …endpoint_event đã ẩn danh, không raw_message… } ],
  "shap": [ { "feature": "…", "label_vi": "…", "value": 1.0, "contribution": 0.3 } ],
  "candidates": [ { "technique_id": "…", "name": "…", "tactic": "…", "confidence": "LOW" } ] }
```
Response 200:
```json
{ "llm_text": { "summary": "≤120 từ", "reasons": [], "suggested_actions": [], "cited_features": [] },
  "faithfulness": 0.8, "prompt_version": "v1", "llm_model": "…", "tokens": 812, "latency_ms": 2400 }
```
Lỗi: 503 `LLM_UNAVAILABLE` (không cấu hình khóa / lỗi mạng / > 20 s); 429 `LLM_QUOTA_EXCEEDED` (+ header `Retry-After`); 502 `LLM_OUTPUT_INVALID` (đã thử lại 1 lần). temperature 0,2; input ≤ 4.000 token. Thứ tự nhà cung cấp: `LLM_PROVIDER` rồi `LLM_FALLBACK_PROVIDER`. Khóa không bao giờ xuất hiện trong log/response.

## 4. `GET /models`
`200 {"run_id":"…","contract_version":"1.0","synthetic":true,"registry":[…model_registry.json…],"loaded":{"W":["iforest","pca","rf","xgb"],"L":["iforest","pca"]}}`

## 5. `POST /reload`
Body `{"run_id":"…"}` → tải artifact đó (từ `ARTIFACT_DIR/<run_id>`), thay thế nguyên tử; lỗi → giữ bản cũ, 422 `{code:"ARTIFACT_INCOMPLETE"}`. API gọi sau khi nạp/kích hoạt artifact.

## Định dạng lỗi
`{"code":"…","status":422,"message":"…","details":[],"traceId":"…"}`
