# Ánh xạ Frontend ↔ Backend ↔ ML Service

Nguồn: SRS Mục 5.1 (Bảng 80), 5.3 (Bảng 81–83), 3.17 (Bảng 72), 3.18, 4.x. Hợp đồng chính thức sẽ là `docs/openapi.yaml` (MAN-SYS-001); tệp này phải khớp với nó. Khi thêm/đổi endpoint, cập nhật cả hai trong cùng thay đổi.

Quy ước chung REST: tiền tố `/api/v1`; JSON UTF-8; thời gian ISO 8601 UTC; phân trang `?page=0&size=20&sort=ts,desc` (size ∈ {20, 50, 100}); OpenAPI tại `/v3/api-docs`, Swagger UI `/swagger-ui.html`; lỗi Problem Details `{code, status, message, details[{field, reason}], traceId}`. Vai trò: `VIEWER+` = VIEWER, ANALYST, ADMIN; `ANALYST+` = ANALYST, ADMIN.

> Quy ước tên trường JSON chưa được SRS chốt hoàn toàn (xem `PRODUCT_STATUS.md` §9 #3). Dưới đây: trường dữ liệu `endpoint_event` giữ snake_case như SRS; tên trường DTO khác là **đề xuất**, chốt trong `openapi.yaml`.

## 1. Trang → API → Topic

| Trang (đường dẫn) | Vai trò xem | Thành phần chính | REST | STOMP | FR |
|---|---|---|---|---|---|
| Đăng nhập `/login` | Khách | Biểu mẫu, thông báo lỗi chung | `POST /auth/login`, `GET /auth/me` | – | AUT-001 |
| Tổng quan `/` | VIEWER+ | KPI, timeline có brush, donut mức độ, top-5 host, top-5 technique, 10 cảnh báo mới | `GET /overview`, `GET /timeline` | `/topic/events`, `/topic/alerts` | OVR-001..003 |
| Cảnh báo `/alerts` (+`?alertId=`) | VIEWER+ (phân loại, xuất, LLM: ANALYST+) | Bảng lọc/tìm/phân trang; drawer: log gốc, điểm từng mô hình, SHAP, ATT&CK, LLM, ngữ cảnh ±10; phân loại; xuất CSV | `GET /alerts`, `GET /alerts/{id}`, `GET /events/{uid}`, `GET /events/{uid}/context`, `PATCH /alerts/{id}/status`, `POST /alerts/status:batch`, `POST /alerts/{id}/explanations/llm`, `GET /alerts/export.csv` | `/topic/alerts` | ALT-001..004, XAI-001..004 |
| Host `/hosts`, `/hosts/:id` | VIEWER+ | Bảng host + điểm rủi ro; scatter timeline theo host + danh sách cảnh báo | `GET /hosts`, `GET /hosts/{id}/timeline` | – | HST-001..002 |
| So sánh mô hình `/models` | VIEWER+ | Bảng mean ± std, ROC/PR chồng, ma trận nhầm lẫn, thanh trượt ngưỡng, chú thích giao thức | `GET /models`, `GET /metrics`, `GET /curves`, `GET /confusion-grid` | – | CMP-001..003 |
| ATT&CK `/attack` | VIEWER+ | Heatmap tactic × technique, chế độ đếm / Phát hiện-Bỏ sót, liên kết sang Cảnh báo | `GET /attack/heatmap?mode=count\|coverage` | – | ATK-001..002 |
| Phát lại `/replay` | ANALYST+ | Chọn kịch bản/tốc độ/chế độ; Play/Pause/Stop/Seek; tiến độ; thư viện tấn công; nút Chèn tấn công; biểu đồ sự kiện chạy; toast cảnh báo | `POST /replay/sessions`, `POST /replay/sessions/{id}/play\|pause\|stop\|seek\|speed\|inject`, `GET /replay/attack-library` | `/topic/replay/{sessionId}`, `/topic/events`, `/topic/alerts` | RPL-001..003, ING-006 |
| Upload `/upload` | ANALYST+ | Kéo thả tệp, lỗi theo dòng, danh sách job, tiến độ | `POST /uploads`, `GET /uploads`, `GET /uploads/{id}`, `DELETE /uploads/{id}` | `/topic/uploads/{jobId}` | UPL-001..003 |
| Benchmark `/benchmark` | VIEWER+ | Thống kê nguồn/split, datasheet, kết luận rò rỉ | `GET /benchmark/stats`, `GET /benchmark/datasheet`, `GET /benchmark/leakage` | – | BEN-001..002 |
| Quản trị `/admin` | ADMIN | Tài khoản, nạp artifact, cài đặt mức độ, nhật ký audit | `/admin/users[/{id}]`, `/admin/imports[/{id}]`, `POST /admin/imports/{id}/activate`, `GET/PUT /settings`, audit (endpoint chưa đặt tên trong SRS) | – | AUT-004, ING-001, SET-001 |
| Giới thiệu `/about` | VIEWER+ | Giải thích điểm, mức độ, ngưỡng, metric, giới hạn dữ liệu cấy | (tĩnh hoặc `GET /settings`, `GET /models`) | – | SRS 2.6 |

Thanh trên mọi trang: bộ chọn kịch bản (T1/T2/T3/LIVE/UPLOAD-*), khoảng thời gian, trạng thái kết nối WebSocket, trạng thái dịch vụ ML/LLM, tài khoản.

## 2. Hợp đồng REST của API nghiệp vụ (Bảng 81)

Đường dẫn dưới đây bỏ tiền tố `/api/v1`.

| Phương thức | Đường dẫn | Vai trò | FR | Ghi chú |
|---|---|---|---|---|
| POST | `/auth/login` | Khách | AUT-001 | → access token (JWT 60 phút) + refresh cookie HttpOnly 24 giờ + vai trò |
| POST | `/auth/logout` | Mọi vai trò | AUT-002 | Thu hồi refresh; idempotent; 204 |
| POST | `/auth/refresh` | Mọi vai trò (cookie) | AUT-002 | |
| GET | `/auth/me` | Mọi vai trò | AUT-001 | |
| GET, POST, PATCH | `/admin/users[/{id}]` | ADMIN | AUT-004 | Tạo, gán vai trò, khóa/mở, đặt lại mật khẩu; không tự khóa, không xóa ADMIN cuối |
| POST, GET | `/admin/imports[/{id}]` | ADMIN | ING-001 | Job nạp artifact từ `/artifacts/<run_id>`; idempotent theo SHA-256 |
| POST | `/admin/imports/{id}/activate` | ADMIN | ING-001 | Kích hoạt lại bản đã nạp |
| POST | `/ingest` | INGEST (`X-Ingest-Token`) | ING-002 | 202 `{accepted, rejected[], event_uids[]}` |
| GET | `/overview` | VIEWER+ | OVR-001, 003 | Tham số `scenario, from, to` |
| GET | `/timeline` | VIEWER+ | OVR-002 | `scenario, from, to, bucket` (≤ 500 điểm) |
| GET | `/alerts` | VIEWER+ | ALT-001 | Lọc: scenario, from, to, host, severity, status, technique, topModel, scoreSource, q (≤ 200 ký tự); phân trang; sort time/score |
| GET | `/alerts/{id}` | VIEWER+ | ALT-002 | Chi tiết + sự kiện thành phần + điểm từng mô hình + SHAP + technique + LLM |
| GET | `/alerts/export.csv` | ANALYST+ | ALT-004 | Theo bộ lọc; ≤ 100.000 dòng |
| PATCH | `/alerts/{id}/status` | ANALYST+ | ALT-003 | `{status, note?}` |
| POST | `/alerts/status:batch` | ANALYST+ | ALT-003 | ≤ 100 cảnh báo |
| POST | `/alerts/{id}/explanations/llm` | ANALYST+ | XAI-003 | Cache hoặc gọi ML `/explain`; ≤ 10 lần gọi mới/phút/người |
| GET | `/events/{uid}` | VIEWER+ | ALT-002 | |
| GET | `/events/{uid}/context` | VIEWER+ | ALT-002 | 10 sự kiện trước và sau cùng host |
| GET | `/hosts` | VIEWER+ | HST-001 | |
| GET | `/hosts/{id}/timeline` | VIEWER+ | HST-002 | ≤ 5.000 điểm, giữ mọi điểm bất thường |
| GET | `/models` | VIEWER+ | CMP-001, NFR-MNT-001 | Từ `model_registry.json` của artifact active |
| GET | `/metrics` | VIEWER+ | CMP-001 | `scenario, variant` (full/dedup) |
| GET | `/curves` | VIEWER+ | CMP-002 | `scenario, models[]` |
| GET | `/confusion-grid` | VIEWER+ | CMP-003 | `scenario, model` → 101 ngưỡng |
| GET | `/attack/heatmap` | VIEWER+ | ATK-001..002 | `mode=count\|coverage`, `scenario, from, to` |
| POST | `/replay/sessions` | ANALYST+ | RPL-001, 003 | `{scenario, speed, scoringMode}` |
| POST | `/replay/sessions/{id}/play\|pause\|stop\|seek\|speed\|inject` | ANALYST+ | RPL-001..002 | seek `{seekPercent}`; speed `{speed}`; inject `{attackScenarioId, targetHostId}` |
| GET | `/replay/attack-library` | ANALYST+ | RPL-002 | Từ `attack_library.json` |
| POST, GET, DELETE | `/uploads[/{id}]` | ANALYST+ (của mình; ADMIN mọi job) | UPL-001..003 | multipart CSV + track |
| GET | `/benchmark/stats` | VIEWER+ | BEN-001 | `bench_stats.json` |
| GET | `/benchmark/datasheet` | VIEWER+ | BEN-002 | `datasheet.md` (render có sanitize ở FE) |
| GET | `/benchmark/leakage` | VIEWER+ | BEN-002 | `leakage_report.json` |
| GET | `/settings` | VIEWER+ | SET-001 | |
| PUT | `/settings` | ADMIN | SET-001 | `{b1, b2, b3, groupingWindowSeconds}` |
| GET | `/actuator/health` | Khách | NFR-AVL-001, OBS-001 | Không có tiền tố `/api/v1` |

Audit: SRS yêu cầu ADMIN "xem audit" (Bảng 72) nhưng không đặt tên endpoint → đề xuất `GET /api/v1/admin/audit` (phân trang, lọc theo actor/action/thời gian); ghi vào `openapi.yaml` khi ký hợp đồng.

## 3. Payload chính

### Ingest (FR-ING-002, ví dụ SRS)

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

Giới hạn: 1–500 sự kiện, ≤ 2 MiB (vượt → 413 `INPUT_INVALID`); `ts` không quá 24 giờ tương lai; sai schema → `rejected[{index, reason}]`; token sai → 401.

### Alert (đề xuất DTO, trường theo SRS 4.1/4.2/4.9)

```json
{ "id": "uuid", "scenario": "T1", "hostId": "h_a91f02c4",
  "firstTs": "...Z", "lastTs": "...Z", "eventCount": 3, "maxScore": 0.97,
  "severity": "CRITICAL", "status": "NEW", "scoreSource": "ONLINE",
  "techniques": [ { "techniqueId": "T1003.001", "name": "LSASS Memory",
                    "tactic": "Credential Access", "confidence": "HIGH", "source": "injected" } ],
  "injected": false, "note": null }
```

### Chi tiết cảnh báo – phần giải thích

```json
{ "shapTop5": [ { "feature": "...", "labelVi": "...", "value": 1.0, "contribution": 0.31 } ],
  "explanationStatus": "OK",
  "llm": { "summary": "...", "reasons": [], "suggestedActions": [], "citedFeatures": [],
           "faithfulness": 0.8, "promptVersion": "v1", "llmModel": "...", "cached": true } }
```

`explanationStatus = "N/A"` khi track không có mô hình giải thích; faithfulness < 0,6 → FE hiện nhãn "Diễn giải có thể không bám sát".

### Metric (đề xuất, nguồn `metrics.json`)

```json
{ "scenario": "T1", "variant": "full", "thresholdPolicy": "P1",
  "rows": [ { "modelId": "xgb", "nSeeds": 3,
              "metrics": { "f1": { "mean": 0.81, "std": 0.01, "status": "OK" },
                           "precision": { "status": "N/A", "reason": "NO_POSITIVE_IN_TRAIN" } } } ] }
```

### CSV xuất (FR-ALT-004, Mục 4.9)

Tên `alerts_<scenario>_<yyyyMMddHHmm>.csv`, UTF-8 có BOM. Cột: `alert_id, scenario, host_id, first_ts, last_ts, event_count, max_score, severity, status, techniques, score_source, note`. Ô bắt đầu `=`, `+`, `-`, `@` → tiền tố `'`.

### Upload CSV (DR-02)

Bắt buộc: `ts, host_id, os_family, log_channel, event_code`. Khuyến nghị: `event_category, user, process_name, parent_process_name, command_line, target, num_args`. `label` chỉ để đối chiếu. ≤ 50 MiB, ≤ 200.000 dòng.

## 4. Kênh STOMP/WebSocket (endpoint `/ws`, Bảng 83)

Xác thực: access token trong khung CONNECT. Client mất kết nối: backoff 1–2–4–8 giây (≤ 30) rồi tải lại qua REST.

| Kênh | Nội dung | Tần suất | FR |
|---|---|---|---|
| `/topic/events` | Lô sự kiện đã chấm: `event_uid, ts, host_id, ensemble, is_anomaly, score_source` | ≤ 4 lần/giây | ING-006 |
| `/topic/alerts` | Cảnh báo mới/cập nhật: `id, severity, status, host_id, techniques` | Khi thay đổi | ING-005, ALT-003 |
| `/topic/replay/{sessionId}` | Trạng thái phiên, con trỏ, thời gian mô phỏng, độ trễ xử lý | Khi thay đổi / định kỳ | RPL-001 |
| `/topic/uploads/{jobId}` | Trạng thái và tiến độ job | ≥ mỗi 2 giây khi chạy | UPL-002 |

Mục tiêu: cảnh báo mới xuất hiện trên Tổng quan và Cảnh báo ≤ 2 giây (p95) kể từ khi nhận sự kiện.

## 5. Hợp đồng nội bộ ML Service (Bảng 82)

Chỉ `api` gọi, qua mạng Docker (`ML_SERVICE_URL=http://ml:8000`). Timeout: `/predict` 200 ms (`ML_TIMEOUT_MS=200`), `/explain` 25 giây. Truyền `traceId` qua header.

| Phương thức | Đường dẫn | Vào → ra | FR |
|---|---|---|---|
| POST | `/predict` | `{track, events[]}` → `{predictions[]: {event_uid, scores{model: norm}, ensemble, is_anomaly, shap_top5, attack_candidates}}` | ING-003, XAI-001..002 |
| POST | `/explain` | `{alert, events, shap, candidates}` → `{llm_text, faithfulness, tokens, latency_ms}` | XAI-003..004 |
| GET | `/models` | Registry đang tải, phiên bản artifact, trạng thái | ING-003 |
| GET | `/health` | Sức khỏe | NFR-OBS-001 |

Lỗi ML/timeout → API dùng điểm tính sẵn (`PRECOMPUTED`) hoặc `UNSCORED` + thử lại 1 lần sau 5 giây (FR-ING-004). Sau khi nạp artifact mới, API báo ML Service tải lại mô hình (UC-05; cơ chế cụ thể chốt khi cài).

## 6. Mã lỗi theo trang (để FE hiển thị đúng)

| Trang | Mã cần xử lý |
|---|---|
| Đăng nhập | `AUTH_INVALID_CREDENTIALS` (thông báo chung), `AUTH_LOCKED` |
| Mọi trang | 401 `AUTH_TOKEN_EXPIRED` → `/login`; 403 `ACCESS_DENIED`; `INPUT_INVALID` (giữ bộ lọc cũ) |
| Cảnh báo | `NOT_FOUND`, `ALERT_INVALID_STATE`, `EXPORT_TOO_LARGE`, `LLM_UNAVAILABLE`, `LLM_QUOTA_EXCEEDED` (tôn trọng Retry-After), `LLM_OUTPUT_INVALID` |
| Phát lại | `REPLAY_INVALID_STATE`, `REPLAY_INJECT_UNSUPPORTED`, `REPLAY_SOURCE_FORBIDDEN` |
| Upload | `UPLOAD_TOO_LARGE`, `UPLOAD_SCHEMA_INVALID`, `JOB_INVALID_STATE` |
| Quản trị | `IMPORT_DUPLICATE`, `IMPORT_VERSION_MISMATCH`, `INPUT_INVALID` |
| Trạng thái dữ liệu (không phải lỗi) | N/A + lý do, `TIMEOUT`, `UNSCORED`, `PRECOMPUTED` → biểu tượng có chú thích |
