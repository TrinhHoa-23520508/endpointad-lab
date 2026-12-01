# Kế hoạch đội agent – MVP chạy được 30/11/2026

Mục tiêu MVP: `docker compose up -d --build` → đăng nhập → ADMIN nạp artifact demo → mọi trang dashboard có dữ liệu → phát lại + chèn tấn công + dự phòng PRECOMPUTED hoạt động; pipeline chạy end-to-end trên dữ liệu tổng hợp và có hướng dẫn chạy trên dữ liệu thật.

Nguồn sự thật: `local-docs/SRS_DIGEST.md` (+ PDF SRS). Hợp đồng chốt: `docs/contracts/*.md` + `api/src/main/resources/db/migration/V1__init.sql`. Quy tắc code: `.claude/clean-code-skill/SKILL.md` + references.

## Sở hữu (chỉ sửa trong vùng của mình; cần đổi vùng khác → SendMessage cho chủ sở hữu)

| Agent | Sở hữu | FR |
|---|---|---|
| `pipeline-data` | `pipeline/data/**`, `pipeline/common/**`, `pipeline/tests/data/**`, `configs/bench.yaml`, `configs/attack_rules.yaml`, `configs/evtx_technique_map.csv`, `configs/schema/bench.schema.json`, `local-docs/DATA_GUIDE.md` | DAT-001..010, BEN data |
| `pipeline-models` | `pipeline/models/**`, `pipeline/xai/**`, `pipeline/demo.py`, `pipeline/tests/models/**`, `pipeline/requirements*.txt`, `configs/exp.yaml`, `tools/validate_artifact.py`, `tools/verify_metrics.py`, `tools/make_figures.py`, `tools/tests/**`, `pipeline/notebooks/**`, `local-docs/TRAINING_GUIDE.md` | MDL-001..009, XAI-001..004 (offline) |
| `ml-service` | `ml-service/**` | ING-003 (phía ML), XAI-001..004 (trực tuyến) |
| `api-core` | `api/` trừ các package của api-realtime; `api/Dockerfile`, `api/mvnw*`, `api/.mvn/**`, `config/SecurityConfig` | AUT-001..004, ING-001, ALT-001..004, HST, OVR, CMP, ATK, BEN, SET, audit |
| `api-realtime` | `com.endpointad.api.{ingest,scoring,alertengine,realtime,replay,upload,explanation,system}` + test tương ứng | ING-002..006, RPL-001..003, UPL-001..003, XAI-003 (proxy) |
| `web` | `web/**` | 11 trang dashboard |
| lead (phiên chính) | `docker-compose.yml`, `.env.example`, `Makefile`, `scripts/**`, `tools/log_sender.py`, `docs/contracts/**`, `docs/team/**`, `local-docs/PRODUCT_STATUS.md` | Tích hợp, NFR-AVL |

Tệp dùng chung đã có sẵn (không đổi chữ ký nếu không báo lead): `pipeline/schema.py`, `pyproject.toml`, `api/pom.xml` (thêm dependency → báo lead + api-core), `common/*`, `auth/JwtService`, `alert/AlertSummary`, `realtime/RealtimePublisher`, `V1__init.sql` (cần cột/bảng mới → tạo `V2__<agent>_*.sql` riêng, không sửa V1).

## Phụ thuộc

```
pipeline-data ──(PROCESSED_DATA_CONTRACT)──> pipeline-models ──(ARTIFACT_CONTRACT, pipeline.models.runtime.TrackScorer)──> ml-service
                                                    │                                                          │
                                                    └──────── artifacts/<run_id>/ ─────> api-core (import) ──> api-realtime (ML_SERVICE_CONTRACT)
web ──(API_CONTRACT)──> api-core + api-realtime
```

Làm song song bằng fixture: mỗi agent tự tạo dữ liệu giả đúng hợp đồng cho test của mình, không chờ.

## Giao thức phối hợp

- Câu hỏi/đề xuất đổi hợp đồng: SendMessage tới chủ sở hữu + lead; ghi một dòng vào `docs/team/COORDINATION.md` (ngày, từ, tới, nội dung, quyết định).
- Không xóa/ghi đè tệp người khác. Không commit (lead commit khi người dùng yêu cầu).
- Xong việc: báo cáo theo mẫu `local-docs/SKILL_FEATURE_WORKFLOW.md` §6 (FR, test, giả định, còn mở).
- Không làm bước MAN-* (giấy phép, khóa thật, ký duyệt, chốt TBD, tag results-v1).
