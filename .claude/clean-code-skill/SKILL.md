---
name: endpointad-clean-code
description: Quy tắc viết code sạch, đúng kiến trúc, đúng SRS và luôn có test cho dự án EndpointAD Lab (pipeline học máy Python 3.11, ML Service FastAPI, API nghiệp vụ Java 21 + Spring Boot 3 + PostgreSQL 16, dashboard React 18 + TypeScript + Vite + shadcn/ui + ECharts, Docker Compose). Dùng mỗi khi viết, sửa, refactor, review code, hoặc lên kế hoạch cài đặt một FR/NFR/BR của dự án.
---

# EndpointAD Lab Clean Code Skill

Skill này áp dụng cho mọi thay đổi code trong dự án. Đọc hết file này trước; chỉ mở file trong `references/` khi chạm vào chủ đề tương ứng. Bối cảnh sản phẩm đầy đủ nằm ở `local-docs/` (bắt đầu từ `local-docs/README.md`).

## Nguồn sự thật (theo thứ tự ưu tiên)

1. `local-docs/SRS_EndpointAD_Lab.pdf` (SRS v1.0, baseline 24/11/2026) là **nguồn sự thật duy nhất**. Mọi thành phần mã phải truy vết được về ít nhất một mã FR/NFR/BR/DR.
2. `local-docs/Planning_EndpointAD_Lab (1).pdf`: lịch 7 ngày, cổng G0–G5, 41 bước thủ công `MAN-XXX-NNN`.
3. `local-docs/SRS_DIGEST.md`: bản tóm tắt có cấu trúc của hai PDF (đọc cái này trước, chỉ mở PDF khi cần chi tiết nguyên văn).
4. `local-docs/PRODUCT_STATUS.md`: trạng thái hiện tại, quyết định TBD đã chốt, việc tiếp theo.

Khi code khác SRS: sửa code cho khớp SRS, **hoặc** đề xuất thay đổi theo Phụ lục I.3 (ghi vào `PRODUCT_STATUS.md` mục "Đề xuất thay đổi"). AI không tự phê duyệt thay đổi yêu cầu, không âm thầm đổi hợp đồng dữ liệu, không ghi đè kết quả đã đóng băng.

## Bối cảnh dự án (không cần hỏi lại)

- Sản phẩm: hệ thống phát hiện bất thường trong log endpoint, chạy cục bộ bằng Docker Compose. Mô hình "tính trước – phục vụ sau": pipeline ngoại tuyến xuất artifact bất biến `artifacts/<run_id>/` (hợp đồng DR-03, phiên bản 1.0) → API nạp vào DB → ML Service chấm điểm sự kiện mới → dashboard hiển thị.
- Bốn khối mã: `pipeline/` (Python CLI: `pipeline.data`, `pipeline.models`), `ml-service/` (FastAPI: `/predict`, `/explain`, `/models`, `/health`, chỉ trong mạng Docker), `api/` (Spring Boot 3, Java 21, Spring Security JWT, JPA, STOMP/WebSocket, Flyway), `web/` (React 18 + TS + Vite + shadcn/ui/Tailwind + ECharts, 11 trang). Ngoài ra `tools/`, `configs/`, `docs/`.
- Dữ liệu: BETH (Linux, track L, kịch bản T2), LMD-2023 (Windows Sysmon, track W, T1; dự phòng ATLASv2 theo TBD-01), EVTX-ATTACK-SAMPLES (cấy vào test → T3). Schema chung `endpoint_event` (DR-01).
- Mô hình: `iforest`, `pca`, `rf`, `xgb`, `deeplog`, `lstm_sup` + `ensemble`; 3 seed {13, 42, 2026}; điểm chuẩn hóa ECDF theo validation; ngưỡng chính sách P1/P2.
- Vai trò: ADMIN, ANALYST, VIEWER + token INGEST. Không tự đăng ký.
- Phần quan trọng nhất cần test kỹ: toàn vẹn đánh giá (BR-03..06), chuẩn hóa ECDF và chọn ngưỡng, ensemble, metric, phân mức độ và gom cảnh báo, máy trạng thái, phân quyền, dự phòng chấm điểm, idempotent.

## Ranh giới: việc AI KHÔNG được làm thay con người

Các bước `MAN-*` (Planning) cần danh tính, giấy phép hoặc trách nhiệm học thuật. AI chỉ được chuẩn bị script, mẫu, bản nháp; **không**: chấp nhận điều khoản dataset, tạo tài khoản/khóa API, sinh hoặc ghi giá trị bí mật thật vào file, ký duyệt (`reviewed_by`, `contracts_signoff.md`, `leakage_decision.md`...), chốt TBD, gắn tag `results-v1`, sửa số liệu thực nghiệm, nộp bài. Nếu công việc bị chặn bởi một bước MAN chưa xong: nêu mã bước, làm phần không bị chặn (ví dụ dùng fixture tổng hợp), ghi vào `PRODUCT_STATUS.md`.

## Quy trình bắt buộc cho mỗi thay đổi

1. **Định vị yêu cầu**: xác định mã FR/NFR/BR/DR/UC liên quan trong `SRS_DIGEST.md`; đọc mệnh đề bắt buộc, ngoại lệ, tiêu chí chấp nhận (Cho trước – Khi – Thì). Kiểm tra TBD/MAN phụ thuộc trong `PRODUCT_STATUS.md`.
2. **Đọc code hiện có** của khối liên quan và tìm thứ tái sử dụng được (xem `references/03-reuse-and-structure.md`).
3. **Viết test trước hoặc song song**: tiêu chí chấp nhận của FR là test đầu tiên phải có (xem `references/05-testing-workflow.md`). Không có test thì chưa xong.
4. **Viết code tối thiểu để test qua**, đặt đúng khối, đúng package, đúng lớp.
5. **Refactor** khi test xanh: đặt lại tên, tách hàm, loại trùng lặp, chỉ dùng pattern khi có áp lực thật.
6. **Chạy kiểm tra**: test của khối, linter (ruff / Spotless+Checkstyle / ESLint), `make check` nếu đã có; với thay đổi pipeline chạy thêm kiểm thử toàn vẹn và `tools/verify_metrics.py`/`tools/validate_artifact.py` khi liên quan.
7. **Tự review** bằng `references/08-review-checklist.md`.
8. **Cập nhật tài liệu**: `local-docs/PRODUCT_STATUS.md` (trạng thái FR, việc tiếp theo, rủi ro), và `FRONTEND_BACKEND_MAPPING.md` / `TESTING.md` / `RUNBOOK.md` / `SETUP.md` nếu hợp đồng, lệnh hoặc cách chạy thay đổi.

Định nghĩa "xong": code + test + kiểm tra bước 6 + cập nhật tài liệu bước 8 nằm cùng một thay đổi. Báo cáo cuối nêu: mã FR đã đáp ứng (toàn bộ hay một phần), test đã thêm, kết quả chạy, điều còn mở.

## Quy tắc cốt lõi (tóm tắt)

| Chủ đề | Quy tắc |
|---|---|
| Đặt tên | Dùng đúng thuật ngữ SRS: `Event`/`endpoint_event`, `Prediction`, `Alert`, `ModelRegistry`, `ArtifactImport`, `ReplaySession`, `UploadJob`, `AttackCandidate`, `Explanation`, `MetricResult`, `Curve`, `Setting`, `AuditLog`; `track` (W/L), `scenario` (T1/T2/T3/LIVE/UPLOAD-<jobId>), `tau`, `scoreNorm`, `margin`, `severity`, `scoreSource`. Không tự đặt từ đồng nghĩa. Đơn vị nằm trong tên (`timeoutMs`, `groupingWindowSeconds`). |
| Hàm | Một việc, ngắn (< 20 dòng mục tiêu), ≤ 3 tham số (nhiều hơn thì gom record/dataclass), không cờ boolean rẽ nhánh, early return. |
| Class/module | Một trách nhiệm; composition hơn kế thừa; inject qua constructor (Java), tham số/Depends (FastAPI), props/hook (React). |
| Hằng số nghiệp vụ | Không số ma thuật. Mọi ngưỡng của SRS (200 ms, 500 sự kiện, 2 MiB, 60 giây gom, 0,25/0,5/0,75, ...) là hằng số có tên hoặc cấu hình có kiểu, định nghĩa một nơi. |
| Lỗi | Dùng đúng mã lỗi SRS Mục 3.18; API trả Problem Details `{code,status,message,details,traceId}` từ một `@RestControllerAdvice` duy nhất; pipeline dừng với mã lỗi và không ghi đè kết quả cũ. Không nuốt lỗi. |
| N/A | Giá trị không tính được là N/A kèm lý do (`NO_POSITIVE_IN_TRAIN`, `TIMEOUT`, `UNSCORED`...), không bao giờ thay bằng 0 (BR-14). Dùng `Optional`/`None`/kiểu union có chủ đích. |
| Comment | Mặc định không viết. Chỉ giữ comment "tại sao", được phép tham chiếu mã yêu cầu (`BR-04`). Xem `references/04-comments-policy.md`. |
| Test | Mỗi hành vi mới: đường chính + biên + lỗi; tiêu chí chấp nhận của FR thành test. Thời gian qua `Clock`/tham số, ngẫu nhiên qua seed. |
| Phạm vi | Chỉ làm đúng FR được giao; không thêm tính năng ngoài SRS (H.4 Ngoài phạm vi), không tối ưu sớm. High trước Medium, Low cuối. |

## Luật bất khả xâm phạm (vi phạm = kết quả hoặc demo sai)

| Mã | Luật | Cách giữ trong code |
|---|---|---|
| BR-03 | Nhãn, metadata nguồn, định danh kỹ thuật không bao giờ là đặc trưng | Danh sách cấm ở một nơi; bước features dừng `FEATURE_FORBIDDEN`; có test tự động |
| BR-04 | Ngưỡng và trọng số ensemble chỉ chọn trên validation; T3 dùng lại τ của T1 | Hàm calibrate/ensemble chỉ nhận mảng validation trong chữ ký; test chứng minh không đọc test |
| BR-05 | Chia theo host (BETH) hoặc thời gian/khối thời gian (LMD); không chia ngẫu nhiên | Test `test_split_disjoint` |
| BR-06 | Sự kiện cấy chỉ ở test; technique cấy không có trong train/val; `label_source=injected` | `INJECTION_TECHNIQUE_SEEN`; test |
| BR-07 | Phát lại chỉ dữ liệu `split=test` của artifact hoạt động | `REPLAY_SOURCE_FORBIDDEN`; test sau phiên 100% event thuộc test |
| BR-08 | Số liệu dashboard/báo cáo lấy từ artifact đóng băng; không sửa tay | Không có endpoint/UI sửa metric; `check_dashboard_consistency.py` |
| BR-09 | LLM chỉ diễn giải, không quyết định nhãn; luôn hiển thị cùng SHAP và huy hiệu bám sát | Luồng chấm điểm không phụ thuộc LLM |
| BR-13 / NFR-SEC-002 | Bí mật chỉ ở `.env` phía máy chủ; không ra trình duyệt, log, tệp xuất, artifact | Không đọc bí mật trong `web/`; log có cấu trúc không chứa token/prompt đầy đủ |
| BR-02 / NFR-DAT-001 | Không commit hay phát hành dữ liệu thô | `.gitignore` chặn `data/`, `artifacts/`, `*.parquet`, `*.evtx`, `*.joblib`, `*.pt`, `.env`; fixture test là dữ liệu tổng hợp |

## Điều tuyệt đối không làm

- Không comment mô tả điều code đã nói, không code chết, không banner, không comment lịch sử.
- Không đặt logic nghiệp vụ trong controller, entity getter/setter, component React hay SQL rải rác.
- Không để ML Service truy cập DB hay công bố cổng ra máy chủ; không để frontend gọi ML Service hoặc LLM trực tiếp.
- Không dùng `static` mutable state, singleton thủ công, `new` trực tiếp cho dependency, `random`/`np.random` toàn cục, `Instant.now()`/`datetime.now()` trực tiếp trong logic.
- Không mã hóa cứng danh sách mô hình ở frontend (NFR-MNT-001); đọc từ API.
- Không render HTML từ dữ liệu log (`dangerouslySetInnerHTML`, `v-html`...). Hiển thị dạng văn bản (NFR-SEC-003).
- Không merge code mới không có test; không hạ ngưỡng kiểm tra để qua; không mock thứ test bằng hạ tầng thật rẻ hơn (DB dùng Testcontainers PostgreSQL 16).
- Không dùng pattern chỉ để "đẹp"; không tạo interface một cài đặt nếu không ở ranh giới (ML Service client, LLM provider, clock).

## Bản đồ tham chiếu

| Khi bạn... | Đọc |
|---|---|
| Viết hay sửa bất kỳ code nào | `references/01-clean-code-principles.md` |
| Cân nhắc pattern, thêm trạng thái, thêm mô hình, thêm nguồn điểm/LLM | `references/02-design-patterns-guide.md` |
| Tạo file/package mới, thêm tiện ích dùng chung, hợp đồng liên khối | `references/03-reuse-and-structure.md` |
| Định viết comment, Javadoc, docstring | `references/04-comments-policy.md` |
| Viết test, cấu hình coverage, `make check` | `references/05-testing-workflow.md` |
| Làm `pipeline/`, `ml-service/`, `tools/` (Python) | `references/06-python-pipeline-ml.md` |
| Làm `web/` (React) | `references/07-frontend-react.md` |
| Chuẩn bị báo hoàn thành | `references/08-review-checklist.md` |
