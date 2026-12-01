# Quy tắc code toàn dự án – EndpointAD Lab

Tệp này là bản ngắn cho người và AI. Quy tắc chi tiết, ví dụ và checklist nằm trong skill `.claude/clean-code-skill/` (`SKILL.md` + `references/`). Khi hai nơi khác nhau, skill chi tiết hơn; khi skill khác SRS, SRS thắng.

## 1. Stack đã chốt (SRS 2.5 – không đổi nếu không qua Phụ lục I.3)

| Khối | Công nghệ | Linter/format | Test |
|---|---|---|---|
| `pipeline/`, `tools/` | Python 3.11; scikit-learn, PyOD, XGBoost, PyTorch, SHAP, drain3, python-evtx, pandas, pyarrow | ruff (lint + format) | pytest |
| `ml-service/` | Python 3.11, FastAPI | ruff | pytest, FastAPI TestClient |
| `api/` | Java 21, Spring Boot 3.x: Web, Security, Data JPA, WebSocket/STOMP, Flyway; PostgreSQL 16 | Spotless (google-java-format) + Checkstyle | JUnit 5, AssertJ, spring-security-test, Testcontainers |
| `web/` | React 18, TypeScript (strict), Vite, shadcn/ui + Tailwind CSS, Apache ECharts | ESLint | Vitest, React Testing Library, MSW |
| Triển khai | Docker Compose: `db`, `ml`, `api`, `web` (nginx) có healthcheck | – | `docker compose up -d` trên máy sạch |

Phiên bản phụ thuộc phải cố định (`requirements.txt`, `pom.xml`, `package-lock.json`). Lựa chọn thư viện ngoài danh sách trên ghi vào `PRODUCT_STATUS.md` mục 10.

## 2. Truy vết

- Mỗi thay đổi gắn với mã FR/NFR/BR/DR. Ghi mã trong mô tả commit/PR, tên test (khi hợp lý) và `PRODUCT_STATUS.md`.
- Không thêm tính năng ngoài SRS (xem `SRS_DIGEST.md` §2 Ngoài phạm vi). Ưu tiên High → Medium → Low.
- Dùng đúng con số, tên trường, mã lỗi, tên endpoint trong SRS. Không tự đặt từ đồng nghĩa.

## 3. Luật toàn vẹn kết quả (không thương lượng)

- BR-03: không dùng nhãn, metadata nguồn, định danh kỹ thuật làm đặc trưng.
- BR-04: ngưỡng và trọng số ensemble chỉ chọn trên validation; T3 dùng τ của T1.
- BR-05: chia theo host (BETH) hoặc thời gian (LMD); không chia ngẫu nhiên.
- BR-06: dữ liệu cấy chỉ ở test, technique cấy không có trong train/val.
- BR-07: phát lại chỉ split test của artifact active.
- BR-08: số liệu dashboard/báo cáo lấy từ artifact đóng băng; không sửa tay, không có tính năng sửa metric.
- BR-14: không tính được → N/A kèm lý do, không bao giờ 0.
- Kết quả đã đóng băng (`results-v1`) không bị ghi đè; thay đổi thực nghiệm tạo `run_id` mới.

## 4. Bí mật và dữ liệu

- Bí mật (`JWT_SECRET`, `ANON_KEY`, `INGEST_TOKEN`, `POSTGRES_PASSWORD`, `LLM_API_KEY`, `LLM_FALLBACK_API_KEY`, mật khẩu seed) chỉ trong `.env` phía server. Không trong code, frontend, log, response, artifact, CSV, ảnh chụp, commit.
- AI không sinh hay ghi giá trị bí mật thật; chỉ cập nhật `.env.example` với placeholder.
- `.gitignore` tối thiểu: `.env`, `data/`, `artifacts/`, `*.parquet`, `*.evtx`, `*.joblib`, `*.pt` (ngoại lệ được commit: `data/raw/CHECKSUMS.txt`).
- Không commit, nộp hay phát hành dữ liệu thô BETH/LMD-2023/EVTX-ATTACK-SAMPLES. Test dùng fixture tổng hợp.
- Dữ liệu gửi LLM chỉ gồm trường đã ẩn danh, không nhãn thật.

## 5. Quy tắc code chung (tóm tắt skill)

- Tên rõ nghĩa theo thuật ngữ SRS; đơn vị trong tên (`timeoutMs`, `groupingWindowSeconds`).
- Hàm ngắn, một việc, ≤ 3 tham số, không cờ boolean rẽ nhánh, early return, lồng ≤ 2 cấp.
- Không số ma thuật: mọi ngưỡng SRS là hằng số/cấu hình có tên ở một nơi.
- Logic nghiệp vụ ở domain/hàm thuần; controller, route handler, component React mỏng.
- Lỗi theo bảng mã SRS 3.18; API trả Problem Details `{code, status, message, details, traceId}` từ một handler duy nhất.
- Thời gian qua `Clock`/tham số; ngẫu nhiên qua seed tường minh.
- Comment: mặc định không viết; chỉ "tại sao" hoặc tham chiếu mã yêu cầu (`// BR-04: ...`). Không code chết, banner, lịch sử.
- Không render HTML từ dữ liệu log; truy vấn tham số hóa; thoát CSV injection.
- Frontend không mã hóa cứng danh sách mô hình; không gọi ML Service/LLM trực tiếp.
- ML Service không truy cập DB, không công bố cổng ra máy chủ.

## 6. Test

- Code mới đi cùng test trong cùng thay đổi; tiêu chí chấp nhận của FR là test đầu tiên (danh sách ở `TESTING.md`).
- Mỗi hành vi: đường chính + biên + lỗi; thao tác idempotent test gửi hai lần; state machine test cạnh cấm.
- DB test bằng Testcontainers PostgreSQL 16; không gọi Kaggle/LLM thật trong test.
- `make check` (lint + test mọi khối + 4 kiểm thử toàn vẹn) phải xanh trước khi báo xong và trước cổng G4.

## 7. Git và review

- Nhánh `main` được bảo vệ: chỉ hợp nhất qua pull request, ≥ 1 người duyệt (MAN-ACC-001). Nếu gói GitHub không hỗ trợ: quy ước "không push thẳng main".
- Tên nhánh: `feat/<fr-id>-<mô-tả-ngắn>` (ví dụ `feat/fr-ing-005-severity`), `fix/...`, `chore/...`, `docs/...`.
- Commit message: dòng đầu ngắn, có mã yêu cầu khi có (`feat(alert): FR-ING-005 gom cảnh báo theo host`). Cấu hình thực nghiệm sau MAN-EXP-001 dùng thông điệp có lý do.
- Review chéo bắt buộc (MAN-SYS-006): `split`, `calibrate`, `ensemble`, `evaluate`, `SecurityConfig`, `AlertStateMachine`, `ReplayService`. Người review ghi mã FR trong nhận xét.
- AI chỉ commit/push khi người dùng yêu cầu. Trước khi push: không có `.env`, dữ liệu thô, artifact trong `git status`.

## 8. Tài liệu đi kèm code

Cùng thay đổi với code, cập nhật: `PRODUCT_STATUS.md` (luôn), `FRONTEND_BACKEND_MAPPING.md` (endpoint/DTO/topic), `TESTING.md` (Test Case ID), `SETUP.md` (biến môi trường, lệnh cài), `RUNBOOK.md` (lệnh vận hành), `pipeline/README.md` và `README.md` gốc (SRS 2.6) khi chúng tồn tại.
