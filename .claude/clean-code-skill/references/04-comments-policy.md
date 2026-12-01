# 04. Chính sách comment

## Nguyên tắc

Code phải tự giải thích bằng tên và cấu trúc. Comment là phương án cuối cùng, và mỗi comment phải trả lời "**Tại sao** code này tồn tại hoặc không thể làm cách khác?", không phải "Code này làm gì?". Áp dụng như nhau cho Java, Python, TypeScript, SQL migration, YAML cấu hình.

## Được phép (hiếm)

| Loại | Ví dụ |
|---|---|
| Tham chiếu nguồn quyết định | `// BR-04: T3 dùng lại tau của T1, không chọn lại ngưỡng` ; `# FR-DAT-007: chuyển sang time_blocks khi split có < 1% dương` |
| Lý do không hiển nhiên | Vì sao chọn cách phản trực giác, kèm ràng buộc bên ngoài (giới hạn thư viện, hành vi Colab, quota LLM) |
| Cảnh báo hệ quả | Thứ tự bắt buộc (fit chỉ trên train trước khi transform val/test) |
| Công thức toán | Một dòng nêu công thức khi cài đặt vector hóa khó nhìn ra: `# m = (s - tau_ens) / (1 - tau_ens)` |
| Tài liệu API công khai | Javadoc cho interface ở ranh giới (`MlServiceClient`), docstring cho hàm public của gói Python được khối khác gọi, mô tả OpenAPI cho endpoint. Ngắn: mục đích, tiền điều kiện, lỗi ném ra |
| Ghi chú giấy phép/trích dẫn | Đầu file xử lý dữ liệu có điều kiện giấy phép (ví dụ GPL-3.0 của EVTX-ATTACK-SAMPLES) |

Mã yêu cầu trong comment phải đúng mã đang có trong SRS. Không dùng comment để thay cho test của tiêu chí chấp nhận.

## Cấm

- Mô tả lại dòng code (`// tăng i`, `# loop over rows`).
- Code bị comment ra. Xóa đi, đã có Git.
- Comment lịch sử, tác giả, ngày sửa. Dùng commit message.
- Banner phân đoạn (`// ===== GETTERS =====`, `# ---- helpers ----`).
- TODO không có mã theo dõi. TODO hợp lệ: `TODO(FR-UPL-003)` hoặc `TODO(#12)` và phải được ghi vào `local-docs/PRODUCT_STATUS.md`. Không để TODO trong phần đã báo "xong".
- Comment bù cho tên tệ. Đổi tên trước.
- Javadoc/docstring lặp lại tên hàm (`"""Gets the name."""`).
- Docstring bắt buộc cho mọi hàm private, getter, component nhỏ.
- Comment chứa bí mật, đường dẫn cá nhân, dữ liệu thô.

## Cách thay comment bằng code

| Thay vì | Làm |
|---|---|
| Comment giải thích khối lệnh | Tách khối thành hàm có tên mô tả |
| Comment giải thích điều kiện | Gán vào biến/hàm có tên (`is_short_window`, `hasHighConfidenceLateralMovement`) |
| Comment giải thích số | Hằng số có tên (`PREDICT_TIMEOUT = Duration.ofMillis(200)`) |
| Comment giải thích hành vi | Test có tên mô tả hành vi |

```python
# nếu validation có đủ dương thì tối đa F1, không thì phân vị 99
if (y_val == 1).sum() >= 30: ...
```

```python
if has_enough_validation_positives(y_val):
    return choose_tau_maximizing_f1(scores_val, y_val)
return choose_tau_at_quantile(scores_val, TARGET_FPR_QUANTILE)
```

## Tên test là tài liệu

```java
@Test
void groupsAnomaliesOfSameHostWithin60SecondsIntoOneAlert() { ... }
```

```python
def test_calibrate_never_receives_test_split(): ...
```

```ts
it('hiển thị N/A kèm lý do khi metric không tính được', ...)
```

Không viết `// given / when / then`; ba khối cách nhau bằng dòng trống. Java có thể dùng `@DisplayName` tiếng Việt khi cần.

## Kiểm tra trước khi hoàn thành

Rà từng comment trong phần thay đổi; xóa nếu thuộc danh sách cấm. Muốn giữ thì phải thuộc một loại trong bảng "Được phép". Không nêu được lý do thì xóa.
