# 08. Checklist review trước khi báo hoàn thành

Tự duyệt từng mục. Mục nào không đạt thì sửa rồi mới báo xong. Với phần mã thuộc danh sách review chéo bắt buộc của MAN-SYS-006 (`split`, `calibrate`, `ensemble`, `evaluate`, `SecurityConfig`, `AlertStateMachine`, `ReplayService`), nêu rõ trong báo cáo rằng cần người review và ghi mã FR liên quan.

## Truy vết và phạm vi

- [ ] Thay đổi gắn với mã FR/NFR/BR/DR cụ thể; không thêm thứ ngoài SRS (H.4 Ngoài phạm vi).
- [ ] Hành vi khớp mệnh đề bắt buộc, ngoại lệ và tiêu chí chấp nhận của FR; con số lấy đúng từ SRS.
- [ ] Không phụ thuộc vào TBD chưa chốt mà không ghi rõ giả định trong `PRODUCT_STATUS.md`.
- [ ] Không làm thay bước MAN (chấp nhận giấy phép, tạo khóa, ký duyệt, chốt TBD, đóng băng kết quả).
- [ ] Hợp đồng (DR-01/02/03, OpenAPI, STOMP) không bị đổi âm thầm; nếu đổi đã đi theo Phụ lục I.3 và cập nhật tài liệu.

## Toàn vẹn kết quả và dữ liệu

- [ ] Không trường cấm trong đặc trưng (BR-03); calibrate/ensemble không đọc test (BR-04); split không giao nhau (BR-05); dữ liệu cấy chỉ ở test (BR-06).
- [ ] Phát lại chỉ dùng split test (BR-07); số liệu dashboard lấy từ artifact, không sửa tay (BR-08).
- [ ] N/A kèm lý do, không thay bằng 0 (BR-14).
- [ ] Seed tường minh; chạy lại cho cùng kết quả.
- [ ] Không dữ liệu thô, artifact, `.env` trong thay đổi (BR-02, NFR-DAT-001).

## Bảo mật

- [ ] Mọi endpoint mới có kiểm tra vai trò phía server theo Bảng 72 và có test quyền.
- [ ] Đầu vào kiểm kích thước/kiểu/miền theo Bảng 7; truy vấn tham số hóa; CSV xuất có thoát injection.
- [ ] Không bí mật trong frontend, log, response, artifact, tệp xuất (BR-13).
- [ ] Không render HTML từ dữ liệu log.
- [ ] Thao tác cần audit (Mục 4.10) đã ghi `AuditLog`.

## Code sạch

- [ ] Tên theo thuật ngữ SRS, đơn vị trong tên.
- [ ] Hàm ngắn, một việc, ≤ 3 tham số, không cờ boolean rẽ nhánh.
- [ ] Không số ma thuật; ngưỡng SRS là hằng số/cấu hình có tên ở một nơi.
- [ ] Tri thức nghiệp vụ chỉ ở một nơi (file 03).
- [ ] Logic nghiệp vụ không nằm trong controller/component/route handler.
- [ ] Lỗi dùng đúng mã SRS, định dạng Problem Details; không nuốt lỗi.
- [ ] Thời gian qua `Clock`/tham số; ngẫu nhiên qua seed.
- [ ] Pattern (nếu có) trả lời được ba câu hỏi ở file 02.

## Comment

- [ ] Không comment mô tả code, code chết, lịch sử, banner.
- [ ] Comment còn lại nêu "tại sao" hoặc tham chiếu mã yêu cầu đúng.
- [ ] TODO (nếu có) có mã theo dõi và đã ghi vào `PRODUCT_STATUS.md`.

## Test

- [ ] Tiêu chí chấp nhận của FR có test; thêm test biên và test lỗi.
- [ ] Thao tác idempotent có test gửi hai lần; state machine có test cạnh cấm.
- [ ] DB test bằng Testcontainers PostgreSQL 16, không mock repository.
- [ ] Không `sleep`, không phụ thuộc thứ tự, không gọi dịch vụ ngoài thật (Kaggle, LLM).
- [ ] Toàn bộ test xanh; linter sạch; `make check` xanh nếu đã có; coverage không giảm.
- [ ] `local-docs/TESTING.md` cập nhật Test Case ID đã viết.

## Tài liệu

- [ ] `local-docs/PRODUCT_STATUS.md` cập nhật trạng thái FR, việc tiếp theo, rủi ro, giả định.
- [ ] `FRONTEND_BACKEND_MAPPING.md` / `SETUP.md` / `RUNBOOK.md` cập nhật nếu endpoint, biến môi trường, lệnh thay đổi.

## Báo cáo cuối

Nêu ngắn gọn: FR nào đáp ứng (toàn bộ/một phần), test đã thêm và kết quả chạy, giả định đã dùng, điều còn mở và bước MAN đang chặn (nếu có). Không kể lại từng bước.
