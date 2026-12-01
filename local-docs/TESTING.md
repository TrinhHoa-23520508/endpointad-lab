# Chiến lược kiểm thử – EndpointAD Lab

Nguồn: SRS (tiêu chí chấp nhận từng FR, Chương 6, Phụ lục D, E, I), Planning Phụ lục B. Quy tắc viết test chi tiết: `.claude/clean-code-skill/references/05-testing-workflow.md`.

## 1. Nguyên tắc

- Mỗi FR được nghiệm thu khi **luồng chính, ngoại lệ, quyền và dữ liệu sau thao tác** đạt tiêu chí chấp nhận (Phụ lục I.1). Tiêu chí chấp nhận = test tự động bắt buộc đầu tiên.
- Phương pháp xác minh SRS: hầu hết FR "Test"; FR-SET-002 "Demo"; NFR theo bảng §5.
- Test viết cùng code; không dùng dữ liệu thô thật trong test (fixture tổng hợp); không gọi Kaggle/LLM thật.
- Test Case ID: `TC-<FR>-NN` (ví dụ `TC-ING-005-01`). SRS Phụ lục E ghi "Chưa thiết kế" – cột "Test" dưới đây được điền dần khi viết test (kèm đường dẫn tệp test).
- Kết quả thực nghiệm (metric mô hình) là **dữ liệu đầu ra**, không thay bằng chứng nghiệm thu chức năng.

## 2. Tầng test và công cụ

| Khối | Công cụ | Chạy |
|---|---|---|
| pipeline, tools | pytest, numpy.testing, pytest-cov | `pytest pipeline tools` |
| ml-service | pytest, FastAPI TestClient | `pytest ml-service` |
| api | JUnit 5, AssertJ, spring-security-test, Testcontainers `postgres:16`, WireMock/MockWebServer cho ML | `./mvnw verify` |
| web | Vitest, React Testing Library, MSW; Playwright (khuyến nghị) | `npm run test` |
| Hệ thống | k6/JMeter, `tools/bench_predict.py`, fault injection Docker, `check_dashboard_consistency.py` | Theo mốc, trước G4 |
| Gộp | `make check` (lint + mọi test + 4 kiểm thử toàn vẹn) | Trước khi báo xong; xanh trước G4 |

## 3. Kiểm thử toàn vẹn bắt buộc (NFR-REP-002 – 4/4 xanh)

| Test | Khẳng định | BR |
|---|---|---|
| `test_no_forbidden_features` | Danh sách đặc trưng không chứa label, label_source, source_dataset, event_uid, EventRecordID, ProcessId, ProcessGuid, host_id, … (Mục 4.6) | BR-03 |
| `test_calibrate_does_not_read_test` | τ và trọng số ensemble không đổi khi thay dữ liệu test; hàm chỉ nhận validation | BR-04 |
| `test_split_disjoint` | Thời gian train/val/test không giao (LMD); host test BETH không có trong train; không cửa sổ trộn split | BR-05 |
| `test_injected_only_in_test` | `label_source=injected` chỉ ở test; technique cấy không có trong train/val | BR-06 |

## 4. Ma trận test theo FR (tiêu chí chấp nhận rút gọn)

| FR | Ưu tiên | Khẳng định chính (Thì…) | Test |
|---|---|---|---|
| AUT-001 | H | Đăng nhập đúng → gọi được `/auth/me`; sai → không mở phiên, thông báo chung; lần sai thứ 5/10 phút → `AUTH_LOCKED` 5 phút | |
| AUT-002 | H | Sau đăng xuất, token cũ bị 401; access hết hạn → `AUTH_TOKEN_EXPIRED`; đăng xuất lặp idempotent; UI về `/login` khi 401 | |
| AUT-003 | H | VIEWER `PATCH /alerts/{id}/status` → 403; ANALYST `POST /admin/users` → 403; INGEST chỉ `POST /ingest`; 403 có audit; ma trận Bảng 72 đạt 100% | |
| AUT-004 | M | Tài khoản mới đăng nhập với vai trò gán; bị khóa không đăng nhập được; mỗi thao tác 1 audit; trùng tên `INPUT_INVALID`; tự khóa/xóa ADMIN cuối `ACCESS_DENIED`; seed 3 tài khoản khi DB rỗng | |
| DAT-001 | H | Số dòng đọc = số dòng từng tệp; in phân phối `evil` theo split; không dòng nào đổi split; thiếu tệp/cột → mã lỗi | |
| DAT-002 | H | Số sự kiện theo lớp khớp công bố ±1% hoặc giải thích trong datasheet; ánh xạ nhãn Normal→0, EoRS/EoHT→1; `label_class` giữ nguyên | |
| DAT-003 | H | Mọi bản ghi có `attack_technique`; không còn kênh Security; danh sách tệp bị bỏ qua được in | |
| DAT-004 | H | Tỷ lệ loại ≤ 0,5%/nguồn hoặc giải thích; `event_uid` không trùng; chạy 2 lần cùng hash tệp | |
| DAT-005 | M | Không còn tên máy/người dùng gốc; cùng đầu vào + khóa → cùng giá trị; thiếu `ANON_KEY` → `CONFIG_INVALID` | |
| DAT-006 | H | Không cửa sổ chứa sự kiện của hai split; mọi sự kiện thuộc ≥ 1 cửa sổ; host < 50 sự kiện → `is_short` + `<PAD>` | |
| DAT-007 | H | Thời gian train/val/test không giao (LMD); host test BETH không trong train; báo cáo nêu chính sách; < 1% dương → time_blocks; `SPLIT_INFEASIBLE` | |
| DAT-008 | H | Tỷ lệ trùng được báo cáo; kết quả có biến thể full và dedup | |
| DAT-009 | H | Không sự kiện cấy nào trong train/val; mọi sự kiện cấy có technique; cùng seed cùng T3; technique đã thấy → `INJECTION_TECHNIQUE_SEEN` | |
| DAT-010 | H | Kết luận theo ngưỡng (≤ 0,75 PASS; ≤ 0,90 WARN; > 0,90 FAIL); dashboard Benchmark hiển thị đúng | |
| DAT-011 | M | Mọi số trong datasheet sinh tự động; thiếu báo cáo → "N/A" | |
| MDL-001 | H | Danh sách đặc trưng ghi vào manifest; không trường cấm (test tự động); fit chỉ trên train | |
| MDL-002 | H | Mỗi mô hình có artifact + thời gian huấn luyện; RF/XGB T2 = N/A `NO_POSITIVE_IN_TRAIN` hiển thị trên dashboard | |
| MDL-003 | H | Điểm DeepLog cửa sổ = tỷ lệ key ngoài top-g; điểm sự kiện = max cửa sổ chứa nó; > 30 phút → `TIMEOUT` | |
| MDL-004 | H | Calibrate không đọc test (review + test); manifest ghi P1/P2; ECDF 1.001 điểm; T3 dùng τ T1 | |
| MDL-005 | H | Trọng số + τens lưu; điểm ensemble tính lại sai số < 1e-6; mô hình N/A bị loại; mọi w = 0 → đều | |
| MDL-006 | H | Mọi metric tính lại từ `predictions.parquet` bằng `verify_metrics.py` sai số < 1e-6; mẫu số 0 → N/A | |
| MDL-007 | H | Bảng so sánh hiển thị mean ± std và `n_seeds`; seed lỗi → tổng hợp phần còn lại | |
| MDL-008 | M | Bảng ablation đủ biến thể (từng mô hình, ensemble đều, tối ưu, leave-one-out) cho T1 và T3 | |
| MDL-009 | H | `validate_artifact.py` PASS; ML Service khởi động chỉ với thư mục artifact; thiếu tệp → `ARTIFACT_INCOMPLETE` | |
| XAI-001 | H | Tổng SHAP + base = đầu ra mô hình sai số < 1e-3 (mẫu 100); tên đặc trưng tiếng Việt; không có → `explanation_status=N/A` | |
| XAI-002 | H | Sự kiện cấy luôn mang technique HIGH đúng bảng; mọi technique có link MITRE; luật lsass (Event ID 10) → T1003.001 LOW; ≤ 3 ứng viên | |
| XAI-003 | M | Top-50 hiển thị không gọi mạng; ≤ 10 lần gọi mới/phút/người; khóa không ở trình duyệt; lỗi/timeout 20 giây → mã lỗi + vẫn SHAP; sai schema không lưu | |
| XAI-004 | M | Huy hiệu bám sát hiển thị; < 0,6 → nhãn cảnh báo; cited rỗng → 0; báo cáo có trung bình/phân bố top-50 | |
| ING-001 | H | Sau nạp, trang So sánh = `metrics.json`; nạp lại không trùng (`IMPORT_DUPLICATE`); sai phiên bản 422; lỗi giữa chừng rollback, giữ active cũ | |
| ING-002 | H | 500 sự kiện hợp lệ → 202 `accepted=500`; gửi lại không trùng; > 500/2 MiB → 413; sai schema → `rejected[]`; token sai 401 | |
| ING-003 | H | Điểm trực tuyến mô hình bảng = điểm tính sẵn sai số < 1e-6; mô hình chuỗi chỉ tham gia khi đủ bộ đệm; `MODEL_NOT_AVAILABLE` | |
| ING-004 | H | Dừng ml khi phát lại → cảnh báo tiếp tục `PRECOMPUTED`; bật lại → `ONLINE` ≤ 30 giây; không có điểm → `UNSCORED`, thử lại 1 lần sau 5 giây | |
| ING-005 | H | Cùng host cách 30 giây → 1 cảnh báo; 90 giây → 2; mức độ khớp công thức mặc định; nâng tối thiểu HIGH theo tactic; UNSCORED không tạo cảnh báo | |
| ING-006 | H | Cảnh báo mới hiện trên Tổng quan và Cảnh báo ≤ 2 giây (p95); `/topic/events` ≤ 4 lần/giây; reconnect backoff | |
| RPL-001 | H | 100× ≥ 100 sự kiện/giây; Pause ≤ 1 giây; Seek 50% đúng vị trí; lệnh sai `REPLAY_INVALID_STATE`; giới hạn 1/người, 2/hệ thống | |
| RPL-002 | H | Chèn T1003.001 ở 10× → cảnh báo chứa technique ≤ 5 giây nếu phát hiện, không thì "bỏ sót"; `injected_live`; track L → `REPLAY_INJECT_UNSUPPORTED` | |
| RPL-003 | H | 100% event_uid đã phát thuộc split test; yêu cầu split khác → `REPLAY_SOURCE_FORBIDDEN` | |
| OVR-001 | H | Giá trị thẻ khớp đếm trực tiếp DB; Precision/Recall khớp `metrics.json` ensemble; N/A có chú thích | |
| OVR-002 | H | Kéo chọn đoạn → KPI và top-N cập nhật; ≤ 500 bucket | |
| OVR-003 | M | Bấm technique T1003.001 → Cảnh báo lọc theo technique đó | |
| ALT-001 | H | Lọc "Critical + T1003.001" chỉ trả cảnh báo thỏa cả hai; 1 triệu sự kiện đạt NFR-PERF-001; bộ lọc trên URL; lọc sai giữ bộ lọc cũ | |
| ALT-002 | H | Tổng quan → chi tiết Critical ≤ 3 bấm; mọi phần tử hiển thị hoặc N/A có lý do; `NOT_FOUND` | |
| ALT-003 | M | NEW→ACK→RESOLVED thành công; RESOLVED→NEW bị từ chối; mỗi chuyển 1 audit; FALSE_POSITIVE cần ghi chú; VIEWER 403 | |
| ALT-004 | M | Số dòng = số cảnh báo của bộ lọc; mở đúng tiếng Việt trong Excel (BOM); thoát `=+-@`; > 100.000 → `EXPORT_TOO_LARGE` | |
| HST-001 | M | Điểm rủi ro = round(100 × max ensemble); bấm host mở timeline | |
| HST-002 | M | Mọi sự kiện bất thường trong khoảng xuất hiện trên biểu đồ kể cả khi lấy mẫu (≤ 5.000 điểm) | |
| CMP-001 | H | Mọi ô khớp `metrics.json` 4 chữ số; N/A kèm lý do; nêu P1/P2 | |
| CMP-002 | H | AUC chú giải khớp `metrics.json`; tắt mô hình → đường biến mất | |
| CMP-003 | M | Tại ngưỡng = τ (làm tròn lưới) giá trị khớp ma trận của CMP-002 | |
| ATK-001 | M | Bấm ô T1059.001 → Cảnh báo lọc, số dòng = số trong ô; rỗng có giải thích | |
| ATK-002 | M | Recall theo technique khớp `metrics.json` khóa `per_technique`; màu xanh/vàng/đỏ đúng ngưỡng; cờ rò rỉ | |
| UPL-001 | M | `samples/upload_valid.csv` được nhận; thiếu cột `ts` bị từ chối nêu tên cột; > 50 MiB/200.000 dòng → 413; > 20% lỗi → REJECTED | |
| UPL-002 | M | 200.000 dòng ≤ 5 phút; tiến độ ≤ mỗi 2 giây; ML lỗi 3 lần → FAILED, giữ dữ liệu đã chấm | |
| UPL-003 | M | Sau xóa, truy vấn sự kiện kịch bản job = 0 dòng; xóa job RUNNING → `JOB_INVALID_STATE`; tự xóa sau 7 ngày | |
| BEN-001 | M | Số liệu khớp `bench_stats.json`; thiếu → N/A | |
| BEN-002 | M | Kết luận và AUC khớp `leakage_report.json` | |
| SET-001 | M | Đổi b3 = 0,6 → cảnh báo mới m = 0,65 là Critical; cảnh báo cũ không đổi; vi phạm ràng buộc `INPUT_INVALID`; audit | |
| SET-002 | L | (Demo) Tải lại giữ lựa chọn; tương phản đạt NFR-USB-002 ở cả hai chế độ | |

## 5. Kiểm chứng NFR

| NFR | Phương pháp | Cách đo / tiêu chí |
|---|---|---|
| PERF-001 | Load test k6/JMeter | DB ≤ 3 triệu sự kiện, 5 người đồng thời; p95 ≤ 1,5 giây cho `/overview`, `/timeline`, `/alerts` (50), `/metrics` |
| PERF-002 | `tools/bench_predict.py` | Lô 50 sự kiện p95 ≤ 200 ms |
| PERF-003 | Demo + đo log | 100×, 10 phút, ≥ 100 sự kiện/giây, không mất sự kiện, UI ≥ 30 fps |
| PERF-004 | Test | 200.000 dòng ≤ 5 phút |
| SEC-001 | Test | BCrypt ≥ 10; khóa JWT ≥ 256 bit từ env; không endpoint nghiệp vụ nào truy cập được khi thiếu token; ma trận quyền 100% |
| SEC-002 | Inspection + công cụ quét | gitleaks 0 phát hiện; tìm khóa trong `web/dist/` = 0 |
| SEC-003 | Test | Bộ đầu vào xấu (SQL, HTML/script, ô `=`) không thực thi, không 500 |
| REL-001 | Fault injection | Tắt ml: không trang lỗi; bật lại phục hồi ≤ 30 giây |
| REL-002 | Test | Nạp artifact, ingest, chuyển trạng thái gửi lặp không tạo trùng |
| AVL-001 | Demo (MAN-SYS-004) | Máy sạch: `docker compose up -d` sẵn sàng ≤ 10 phút (gồm build) / ≤ 2 phút |
| USB-001 | Usability (MAN-SYS-002) | 3/3 người ngoài nhóm giao diện: Tổng quan → Critical + hiểu lý do ≤ 60 giây, ≤ 3 bấm |
| USB-002 | Inspection | Tương phản ≥ 4,5:1 cả hai chế độ; mức độ không chỉ màu; bàn phím |
| MNT-001 | Test | Thêm mô hình giả `lof` vào registry → hiện trên trang So sánh, không sửa FE |
| MNT-002 | Inspection | Cấu trúc thư mục, linter, unit test metric/ECDF/mức độ/máy trạng thái; `make check` xanh |
| PRT-001 | Demo | Chạy trên ≥ 2 HĐH của thành viên |
| CMP-001 | Test (MAN-SYS-003) | 11 trang × Chrome/Edge/Firefox × 1366×768 và 1920×1080, không lỗi chặn |
| REP-001 | Analysis | `make reproduce` trên máy khác: cổ điển trùng 4 chữ số, học sâu lệch ≤ 0,01 F1 |
| REP-002 | Test | 4/4 kiểm thử toàn vẹn (§3) |
| DAT-001 | Inspection | `git ls-files` không có dữ liệu thô; datasheet ghi giấy phép, trích dẫn |
| DAT-002 | Test | `tools/check_dashboard_consistency.py` khớp 100% ô trang So sánh |
| OBS-001 | Inspection | Log JSON có traceId; truy vết một ingest qua api và ml |

## 6. Điều kiện nghiệm thu (Phụ lục I)

- 100% FR High (37), ≥ 80% FR Medium (≥ 16/20).
- Đạt: toàn bộ NFR-SEC, NFR-REP-002, NFR-DAT-001, NFR-DAT-002, NFR-REL-001, NFR-AVL-001.
- Mọi TBD đã chốt hoặc ghi rõ ảnh hưởng; cổng G0–G5 đã qua.
- Bằng chứng mỗi mục: mã test/kịch bản demo, cấu hình, dữ liệu vào, kết quả quan sát (ảnh/log/tệp đo), Pass/Fail/Blocked, người và ngày. Ghi môi trường: phiên bản Docker, Java, Python, Node, trình duyệt, `run_id` active, LLM, `.env` (không ghi giá trị).
- Checklist chi tiết: Planning Phụ lục B (dùng ở G3/G4).

## 7. Dữ liệu test

- Fixture tổng hợp nhỏ mô phỏng đúng cột BETH/LMD/EVTX (không sao chép dữ liệu thật) trong `tests/fixtures/` của từng khối.
- Artifact mini tổng hợp đúng DR-03 dùng chung cho test api, ml-service và MSW của web; tạo bằng một script/fixture duy nhất.
- `samples/upload_valid.csv`: CSV minh họa hợp lệ theo DR-02 (dữ liệu tổng hợp).
