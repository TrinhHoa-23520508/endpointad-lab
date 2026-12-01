# local-docs – Bộ tài liệu dẫn đường cho phiên AI và thành viên mới

Thư mục này giúp bất kỳ phiên AI (Claude Code) hay thành viên nào **nắm toàn bộ bối cảnh EndpointAD Lab và tiếp tục cài đặt** mà không phải hỏi lại.

## EndpointAD Lab là gì (30 giây)

Đồ án môn học (UIT, 2026): hệ thống web chạy cục bộ bằng Docker Compose phát hiện bất thường trong log thiết bị đầu cuối. Pipeline Python gộp các bộ dữ liệu công khai (BETH – Linux, LMD-2023 – Windows Sysmon, EVTX-ATTACK-SAMPLES – mẫu tấn công) thành benchmark chuẩn hóa, huấn luyện 6 mô hình (Isolation Forest, PCA, Random Forest, XGBoost, DeepLog, LSTM có giám sát) + ensemble, tạo giải thích SHAP / ATT&CK / LLM và xuất artifact. API Spring Boot nạp artifact, nhận log ("bắn log"), gọi ML Service (FastAPI) chấm điểm, tạo cảnh báo, đẩy WebSocket tới dashboard React 11 trang. Mục tiêu điểm 9; phạm vi 1 tuần (25/11–01/12/2026).

## Nguồn sự thật (thứ tự ưu tiên)

| # | Tài liệu | Vai trò |
|---|---|---|
| 1 | `SRS_EndpointAD_Lab.pdf` | **Nguồn sự thật duy nhất** cho yêu cầu (FR/NFR/BR/DR/UC). Code phải truy vết được về SRS |
| 2 | `Planning_EndpointAD_Lab (1).pdf` | Lịch D1–D7, cổng G0–G5, 41 bước thủ công `MAN-*` |
| 3 | `SRS_DIGEST.md` | Tóm tắt có cấu trúc của hai PDF – đọc cái này thay vì PDF |
| 4 | Các tệp `.md` còn lại | Trạng thái, quy tắc, cách chạy, cách test, ánh xạ FE–BE |

Mâu thuẫn giữa `.md` và PDF → PDF thắng, sửa `.md`. Mâu thuẫn giữa code và SRS → sửa code, hoặc đề xuất thay đổi theo SRS Phụ lục I.3 (ghi vào `PRODUCT_STATUS.md`).

## Thứ tự đọc cho một phiên AI mới

1. `PRODUCT_STATUS.md` – đang ở đâu, quyết định nào đã chốt, việc tiếp theo là gì.
2. `SKILL_FEATURE_WORKFLOW.md` – quy trình làm một tính năng và ranh giới AI/con người.
3. `SRS_DIGEST.md` – phần yêu cầu liên quan tới việc sắp làm.
4. `CODING_RULES.md` + skill `.claude/clean-code-skill/SKILL.md` – quy tắc viết code.
5. Theo việc: `FRONTEND_BACKEND_MAPPING.md` (API/trang), `TESTING.md` (test), `SETUP.md` (môi trường), `RUNBOOK.md` (vận hành, demo).

## Bản đồ tài liệu

| Tệp | Nội dung | Cập nhật khi |
|---|---|---|
| `README.md` | Tệp này: tổng quan và chỉ mục | Thêm/bớt tài liệu |
| `SRS_DIGEST.md` | Toàn bộ yêu cầu SRS + Planning dạng bảng | SRS đổi phiên bản (Phụ lục I.3) |
| `PRODUCT_STATUS.md` | Trạng thái FR, TBD, cổng, rủi ro, việc tiếp theo, nhật ký phiên | **Cuối mỗi phiên làm việc** |
| `SKILL_FEATURE_WORKFLOW.md` | Quy trình từng bước cho một FR, mẫu bàn giao | Quy trình đổi |
| `CODING_RULES.md` | Quy tắc code toàn dự án, Git, bí mật, dữ liệu | Nhóm thống nhất quy tắc mới |
| `FRONTEND_BACKEND_MAPPING.md` | Trang ↔ REST ↔ STOMP ↔ vai trò ↔ FR; hợp đồng ML Service | Endpoint/DTO đổi |
| `TESTING.md` | Chiến lược test, test bắt buộc theo FR, kiểm chứng NFR | Thêm test/Test Case ID |
| `SETUP.md` | Cài đặt môi trường, `.env`, tải dữ liệu, chạy từng khối | Lệnh/biến môi trường đổi |
| `TEAM_SETUP_TRAINING_GUIDE.md` | **Cho thành viên nhóm**: cài đặt, tải dữ liệu thật, notebook Colab tự động, chọn mô hình tốt nhất, nạp artifact, xử lý sự cố | Quy trình dữ liệu/huấn luyện đổi |
| `RUNBOOK.md` | Vận hành, demo, fault drill, phát hành, xử lý sự cố | Quy trình vận hành đổi |

## Skill cho AI

Skill quy tắc code: `.claude/clean-code-skill/` (`SKILL.md` + `references/01..08`). Lưu ý: Claude Code tự phát hiện skill dự án ở `.claude/skills/<tên-skill>/SKILL.md`; nếu skill không tự kích hoạt, chuyển thư mục sang `.claude/skills/endpointad-clean-code/` hoặc yêu cầu phiên AI đọc `SKILL.md` trực tiếp.

## Thuật ngữ nhanh

| Thuật ngữ | Nghĩa |
|---|---|
| Track W / L | Nhánh Windows (LMD-2023 + mẫu cấy) / Linux (BETH) |
| T1 / T2 / T3 | Kịch bản: Windows cùng nguồn chia thời gian / Linux host chưa thấy / T1 + tấn công cấy kỹ thuật chưa thấy |
| LIVE, UPLOAD-<jobId> | Kịch bản của sự kiện gửi qua ingest / upload |
| τ, τens, P1/P2 | Ngưỡng một mô hình / ensemble; chính sách chọn ngưỡng (tối đa F1 / phân vị 99%) |
| ECDF | Chuẩn hóa điểm về [0,1] theo phân phối điểm validation |
| Biên m | (s − τens)/(1 − τens), quyết định mức độ |
| Artifact | Thư mục `artifacts/<run_id>/` bất biến do pipeline xuất (hợp đồng DR-03 v1.0) |
| PRECOMPUTED / ONLINE / UNSCORED | Nguồn/trạng thái điểm của sự kiện |
| MAN-XXX-NNN | Bước bắt buộc con người làm (Planning) |
| TBD-NN | Quyết định chờ chốt (SRS Phụ lục F) |
| G0–G5 | Cổng chất lượng của Planning |
| N/A | Không áp dụng/không tính được – **không** đồng nghĩa 0 |
