# Quy trình làm một tính năng (cho phiên AI và thành viên)

Tệp này mô tả **cách** làm việc; **quy tắc code** ở `.claude/clean-code-skill/SKILL.md`; **yêu cầu** ở `SRS_DIGEST.md`; **đang ở đâu** ở `PRODUCT_STATUS.md`.

## 1. Đầu phiên (5 phút)

1. Đọc `PRODUCT_STATUS.md`: nhật ký phiên gần nhất, FR đang 🟨/⛔, TBD đã chốt, việc tiếp theo, đề xuất thay đổi chờ duyệt.
2. Kiểm tra kho thực tế khớp trạng thái ghi (thư mục, test có xanh không: `make check` hoặc test từng khối). Lệch → sửa `PRODUCT_STATUS.md` trước.
3. Nạp skill: đọc `.claude/clean-code-skill/SKILL.md` (nếu Claude Code chưa tự kích hoạt).
4. Xác định việc của phiên: theo yêu cầu người dùng; nếu không có, lấy mục "Việc tiếp theo" (ưu tiên High trong giai đoạn hiện tại).

Nếu thông tin cần thiết thuộc quyết định con người (TBD, lịch, phạm vi) và không có trong tài liệu: hỏi người dùng ngắn gọn **một lần**, trong lúc đó làm phần không phụ thuộc.

## 2. Làm một FR – từng bước

| Bước | Việc | Đầu ra |
|---|---|---|
| 1. Hiểu | Đọc FR trong `SRS_DIGEST.md` (mệnh đề, ngoại lệ, tiêu chí chấp nhận, BR liên quan); mở PDF SRS đúng trang nếu cần câu chữ gốc | Danh sách hành vi + con số cần đúng |
| 2. Phụ thuộc | Kiểm TBD/MAN/FR tiền đề; hợp đồng (DR-01/02/03, OpenAPI) liên quan | Giả định ghi vào `PRODUCT_STATUS.md` nếu có |
| 3. Thiết kế nhỏ | Chọn khối, package, tên theo thuật ngữ SRS; tìm thứ tái sử dụng (skill ref 03) | – |
| 4. Test trước | Viết test tiêu chí chấp nhận + biên + lỗi (`TESTING.md` §4) | Test đỏ |
| 5. Cài đặt | Code tối thiểu để xanh; hằng số SRS có tên; lỗi đúng mã | Test xanh |
| 6. Refactor | Tên, tách hàm, bỏ trùng; không pattern thừa | Test vẫn xanh |
| 7. Kiểm tra | Linter + test khối + kiểm thử toàn vẹn (nếu pipeline) + `make check` nếu có | Kết quả chạy |
| 8. Review | `references/08-review-checklist.md` | Sửa mục không đạt |
| 9. Tài liệu | `PRODUCT_STATUS.md` (FR ✅/🟨, test ID, nhật ký), `TESTING.md` (Test Case ID), `FRONTEND_BACKEND_MAPPING.md` / `SETUP.md` / `RUNBOOK.md` nếu đổi | Tài liệu khớp code |
| 10. Báo cáo | FR đáp ứng, test + kết quả, giả định, việc còn mở, bước MAN đang chặn | Tin nhắn ngắn |

Một FR có thể xong qua nhiều phiên; đánh dấu 🟨 và ghi rõ phần đã/ chưa xong.

## 3. Ranh giới AI ↔ con người

AI **làm được**: viết code, test, script, cấu hình mẫu, `.env.example` (placeholder), bản nháp `openapi.yaml`, bản nháp `configs/attack_rules.yaml`/`evtx_technique_map.csv` (đánh dấu "chưa duyệt"), bản nháp tài liệu, chạy pipeline trên dữ liệu người dùng đã tải sẵn khi được yêu cầu.

AI **không làm** (bước MAN – Planning Chương 3, lý do L1–L5):

| Loại | Ví dụ | Bước |
|---|---|---|
| Pháp lý / giấy phép | Chấp nhận điều khoản Kaggle, đọc và quyết định giấy phép LMD-2023, GPL-3.0 | MAN-DATA-001..004 |
| Danh tính / bí mật | Tạo tài khoản, API token, khóa LLM; sinh và ghi giá trị `.env` thật; thu hồi khóa | MAN-ACC-002..004 |
| Phán đoán chuyên môn | Ký duyệt ánh xạ schema/ATT&CK (`reviewed_by`), chốt danh sách T3, quyết định PASS/WARN/FAIL rò rỉ, duyệt split, kiểm tra kết quả "quá đẹp", đọc kiểm diễn giải LLM | MAN-REV-*, MAN-EXP-003/004 |
| Quyết định | Chốt bất kỳ TBD; đổi phạm vi; phê duyệt thay đổi SRS | Phụ lục F, I.3 |
| Đóng băng | Tạo tag `results-v1`, sửa/ghi đè số liệu đã đóng băng | MAN-EXP-006 |
| Người–người / cuối cùng | Ký hợp đồng API, đánh giá UX, chạy máy sạch, rà bí mật cuối, demo với GV, nộp bài | MAN-SYS-*, MAN-ADV-*, MAN-DOC-* |

Khi bị chặn bởi bước MAN: nêu mã bước, tiếp tục bằng fixture tổng hợp/cấu hình mặc định có đánh dấu, ghi ⛔ hoặc giả định vào `PRODUCT_STATUS.md`.

AI chỉ commit/push/tạo PR khi người dùng yêu cầu.

## 4. Khi phát hiện SRS chưa rõ hoặc cần đổi

1. Không âm thầm đổi hành vi/hợp đồng.
2. Ghi vào `PRODUCT_STATUS.md` §9 theo mẫu:

```
| # | Vấn đề (mã yêu cầu, trang SRS) | Đề xuất + tác động (UC, hợp đồng, test, artifact) | Chờ chốt |
```

3. Nếu cần làm tiếp: chọn phương án ít rủi ro nhất, cô lập sau cấu hình/hằng số để đổi dễ, ghi rõ là giả định.
4. Khi trưởng nhóm duyệt: cập nhật `SRS_DIGEST.md` + ghi chú cần sửa PDF SRS (Lịch sử phiên bản) – việc sửa PDF là của con người (MAN-ADV-003).

## 5. Cuối phiên (bắt buộc)

Cập nhật `PRODUCT_STATUS.md`:

- Bảng FR/NFR: trạng thái + Test.
- Mục 7 "Việc tiếp theo": 1–3 việc cụ thể kế tiếp.
- Mục 8 "Rủi ro", mục 10 "Quyết định kỹ thuật" nếu có.
- Thêm một dòng vào đầu "Nhật ký phiên":

```
| YYYY-MM-DD | <AI/tên> | <đã làm, ngắn> | <FR-...> | <còn mở / bị chặn bởi MAN-...> |
```

## 6. Mẫu báo cáo cuối việc

```
Đã làm: FR-ING-005 (đầy đủ) – gom cảnh báo theo host + phân mức độ.
Test: TC-ING-005-01..06 (api/src/test/.../AlertGrouperTest, SeverityClassifierTest) – xanh; ./mvnw verify xanh.
Giả định: mốc mức độ mặc định 0,25/0,5/0,75 (TBD-05 chưa chốt).
Còn mở: phát /topic/alerts (FR-ING-006) chưa nối.
Cần người: review chéo AlertStateMachine (MAN-SYS-006).
```

## 7. Thứ tự ưu tiên khi thời gian gấp

1. Luồng demo High: nạp artifact → Tổng quan/Cảnh báo/chi tiết → phát lại + chèn tấn công + dự phòng → So sánh mô hình.
2. Toàn vẹn kết quả (BR-03..06) và bảo mật (NFR-SEC) – điều kiện nghiệm thu bắt buộc.
3. Medium rẻ và có giá trị trình diễn (phân loại cảnh báo, CSV, Benchmark, heatmap, Cài đặt) cho đủ ≥ 16/20.
4. Low (FR-SET-002) chỉ sau G4.

Phương án dự phòng chấp nhận được theo SRS/Planning: dùng điểm tính sẵn khi ML chậm; 1 seed (`n_seeds=1`) khi hết thời gian huấn luyện chuỗi; bỏ mô hình lỗi khỏi ensemble; tắt LLM giữ SHAP; frontend đọc JSON tĩnh nếu API trễ (R6). Mọi phương án dự phòng phải ghi vào `PRODUCT_STATUS.md` và báo cáo.
