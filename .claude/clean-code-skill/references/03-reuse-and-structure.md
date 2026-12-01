# 03. Tái sử dụng và cấu trúc

Nếu kho đã có code với bố cục khác bố cục dưới đây, **theo bố cục đang có** và ghi lệch vào `local-docs/PRODUCT_STATUS.md`. Các thư mục cấp cao là bắt buộc (MAN-ACC-001, NFR-MNT-002); cấu trúc bên trong là quy ước đề xuất của skill.

## Bố cục kho

```
endpointad-lab/
├── pipeline/                 Python 3.11 – gói pipeline (CLI ngoại tuyến)
│   ├── data/                 FR-DAT-*: ingest, normalize, window, split, dedup, inject, leakage, datasheet
│   ├── models/               FR-MDL-*: features, detectors, calibrate, ensemble, evaluate, ablation, export
│   ├── explain/              FR-XAI-*: shap, attack_map, llm (dùng chung với ml-service qua gói chung hoặc copy có test)
│   ├── notebooks/            train_sequence.ipynb (Colab, MAN-ACC-006)
│   └── README.md             lệnh chạy pipeline (SRS 2.6)
├── ml-service/               FastAPI: /predict /explain /models /health (nội bộ)
├── api/                      Spring Boot 3, Java 21, Maven/Gradle, Flyway
├── web/                      React 18 + TS + Vite + shadcn/ui + Tailwind + ECharts
├── tools/                    sample_events.py, verify_metrics.py, validate_artifact.py,
│                             check_dashboard_consistency.py, bench_predict.py, plot_margin.py,
│                             make_figures.py, log_sender.py
├── configs/                  bench.yaml, exp.yaml, schema/*.json, evtx_technique_map.csv,
│                             attack_rules.yaml, attack_catalog.json, evtx_inventory.csv,
│                             feature_labels.vi.json
├── samples/                  upload_valid.csv (dữ liệu minh họa tổng hợp, không phải dữ liệu thật)
├── docs/                     openapi.yaml, data_sources.md, datasheet, reviews/, decisions.md ...
├── data/                     (gitignored) raw/<source>/, processed/, raw/CHECKSUMS.txt được commit
├── artifacts/                (gitignored) <run_id>/
├── docker-compose.yml        db, ml, api, web có healthcheck (NFR-AVL-001)
├── .env.example              mẫu biến môi trường (không có giá trị thật)
└── Makefile                  make check, make reproduce
```

## Bố cục `api` (đề xuất, theo tính năng)

```
com.endpointad.api
├── auth          FR-AUT-001..003: login/logout/refresh/me, JWT, SecurityConfig, khóa đăng nhập
├── user          FR-AUT-004: quản lý tài khoản, seed 3 tài khoản từ .env
├── artifact      FR-ING-001: ArtifactImport, đọc /artifacts, kích hoạt phiên bản
├── event         Event, Prediction, /events/{uid}, /events/{uid}/context
├── ingest        FR-ING-002: POST /api/v1/ingest, X-Ingest-Token
├── scoring       FR-ING-003/004: MlServiceClient, PrecomputedScores, retry UNSCORED
├── alert         FR-ING-005, FR-ALT-001..004: gom cảnh báo, mức độ, trạng thái, CSV
├── explanation   FR-XAI-001..004 phía API: SHAP đã lưu, yêu cầu LLM, giới hạn 10 lần/phút/người
├── replay        FR-RPL-001..003: ReplaySession, attack-library, inject
├── upload        FR-UPL-001..003: UploadJob, worker, dọn 7 ngày
├── analytics     FR-OVR, FR-HST, FR-CMP, FR-ATK, FR-BEN: truy vấn đọc cho dashboard
├── settings      FR-SET-001
├── audit         AuditLog (Mục 4.10)
├── realtime      STOMP config, publisher có throttle
└── common        Problem Details, mã lỗi, Clock config, traceId filter, CSV escaping
```

Mỗi gói chia `web` (controller, DTO) → `application` (service, giao dịch) → `domain` (entity, enum, quy tắc thuần) → `infrastructure` (repository, client HTTP). `domain` không import Spring Web. Controller mỏng: kiểm tra đầu vào (Bean Validation) và gọi service.

## Bố cục `ml-service` và `web`

- `ml-service/app/`: `main.py` (khởi tạo, nạp artifact khi start), `routes/` (predict, explain, models, health), `scoring/` (feature pipeline, ECDF, ensemble, bộ đệm chuỗi theo host), `explain/` (SHAP, ATT&CK, LLM), `settings.py` (Pydantic Settings đọc env).
- `web/src/`: `pages/` (11 trang), `components/` (dùng chung: SeverityBadge, NaValue, ScoreSourceBadge, EmptyState, ErrorState...), `features/<tên>/` (hook + component của từng tính năng), `api/` (client sinh từ OpenAPI + STOMP client), `lib/` (định dạng thời gian, số).

## Quyết định tái sử dụng

Trước khi viết mới, theo thứ tự:

1. Tìm trong khối hiện tại có hàm/lớp làm việc tương tự.
2. Tìm trong `common` (api), gói dùng chung (Python), `components/` và `lib/` (web).
3. Tìm thư viện đã khai báo (scikit-learn, PyOD, pandas, Spring, ECharts, shadcn/ui) trước khi tự viết.
4. Chỉ khi cả ba không có mới viết mới.

Gần giống nhưng không khớp: mở rộng nếu thay đổi nhỏ và có test; nếu phải bẻ cong ý nghĩa thì tạo mới, đặt tên khác.

## Quy tắc ba lần

- Lần đầu: viết thẳng. Lần hai: chấp nhận trùng. Lần ba: rút ra hàm/lớp chung, có test riêng, thay cả ba nơi.
- Ngoại lệ: trùng lặp **tri thức nghiệp vụ** (công thức, ngưỡng, danh sách cấm) phải gom ngay từ lần hai.

## Một nơi cho mỗi tri thức

| Tri thức (nguồn SRS) | Nơi duy nhất (đề xuất) |
|---|---|
| Danh sách trường cấm làm đặc trưng (BR-03, Mục 4.6) | `pipeline/models/forbidden_features.py` + test |
| Sinh `event_uid` = SHA-256(`source_dataset|source_file|row_or_record_id`) | Một hàm trong pipeline; API có hàm tương đương cho LIVE/UPLOAD với test chéo |
| Ẩn danh HMAC-SHA-256 `h_`/`u_` + 8 hex (FR-DAT-005) | `pipeline/data/anonymize.py` |
| ECDF 1.001 phân vị + chọn τ P1/P2 (FR-MDL-004) | `pipeline/models/calibrate.py`; ML Service đọc `ecdf.json` đã xuất, không tính lại |
| Công thức ensemble và chuẩn hóa lại trọng số khi thiếu mô hình (FR-MDL-005, FR-ING-003) | Hàm thuần dùng chung pipeline/ML Service |
| Định nghĩa metric (Phụ lục D) | `pipeline/models/metrics.py`; `tools/verify_metrics.py` cài độc lập để đối chiếu |
| Biên m, mức độ, nâng mức theo tactic (FR-ING-005) | `alert/domain/SeverityClassifier` |
| Gom cảnh báo cùng host ≤ khoảng gom (FR-ING-005, FR-SET-001) | `alert/domain/AlertGrouper` |
| Bảng chuyển trạng thái (Mục 3.16) | Enum tương ứng |
| Ma trận quyền (Bảng 72) | `SecurityConfig` + test tham số hóa duy nhất |
| Mã lỗi và HTTP status (Mục 3.18) | `common/error/ErrorCode` enum + một `@RestControllerAdvice` |
| Thoát CSV injection (`=`,`+`,`-`,`@` → tiền tố `'`) | `common/csv/CsvCellEscaper` |
| Faithfulness = \|cited ∩ top5\| / \|cited\| (FR-XAI-004) | Một hàm trong module LLM |
| Màu + chữ mức độ, hiển thị N/A | `web/src/components/SeverityBadge.tsx`, `NaValue.tsx` |
| Ngưỡng/giới hạn SRS (lô 500, 2 MiB, 50 MiB, 200.000 dòng, 100.000 dòng xuất, 10 lần LLM/phút...) | Hằng số có tên hoặc `@ConfigurationProperties` / Pydantic Settings; giá trị mặc định cài đặt người dùng trong Flyway migration |

## Hợp đồng liên khối (không tự ý đổi)

| Hợp đồng | Tệp chuẩn | Ai dùng |
|---|---|---|
| DR-01 `endpoint_event` | `configs/schema/endpoint_event.json` | pipeline, ingest, upload, DB |
| DR-02 CSV upload | `configs/schema/upload_csv.json` (hoặc mô tả trong openapi) | api, web |
| DR-03 artifact v1.0 | `tools/validate_artifact.py` + `configs/schema/*.json` | pipeline, api, ml-service |
| REST + STOMP | `docs/openapi.yaml` (đã ký MAN-SYS-001) | api, web (mock Prism) |
| ML Service nội bộ | mục ML trong `docs/openapi.yaml` hoặc `ml-service` OpenAPI | api, ml-service |

Thay đổi hợp đồng = thay đổi yêu cầu → Phụ lục I.3; cập nhật schema, validator, test và `local-docs/FRONTEND_BACKEND_MAPPING.md` trong cùng thay đổi.

## Hàm thuần tách khỏi I/O

- Công thức (metric, ECDF, ensemble, mức độ, gom cảnh báo, faithfulness, điểm rủi ro host = `round(100 × max ensemble)`) viết thành hàm thuần: đầu vào rõ, đầu ra rõ, không đọc đồng hồ, tệp hay DB.
- Lớp điều phối đọc dữ liệu, gọi hàm thuần, ghi kết quả. Phần khó nhất test bằng bảng ví dụ, không cần Spring/FastAPI.

## DTO và ánh xạ

- Mỗi endpoint có request/response record riêng. Không dùng chung DTO giữa endpoint chỉ vì giống nhau lúc này.
- Ánh xạ entity ↔ DTO viết tay trong mapper nhỏ có test (hoặc MapStruct nếu nhóm đồng ý).
- Frontend dùng kiểu sinh từ `docs/openapi.yaml`; không tự khai báo lại kiểu response.

## Cấu hình và hằng số

- Không số ma thuật. Bí mật chỉ đọc từ env (xem `local-docs/SETUP.md` mẫu `.env.example`).
- Cấu hình thực nghiệm ở `configs/exp.yaml`, `configs/bench.yaml`; sau MAN-EXP-001 ("exp: freeze config v1") mọi thay đổi phải ghi lý do.
