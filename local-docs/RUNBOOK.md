# Runbook vận hành và trình diễn – EndpointAD Lab

Nguồn: SRS (FR-ING, FR-RPL, NFR-REL/AVL/SEC/OBS, Phụ lục I), Planning (MAN-EXP-006/007, MAN-SYS-004/005, MAN-DOC-004/005, Phụ lục C). Lệnh đánh dấu **(dự kiến)** phụ thuộc mã chưa có – cập nhật khi cài xong.

## 1. Khởi động / dừng

```bash
docker compose up -d --build          # khởi động (NFR-AVL-001)
docker compose ps                     # db, ml, api, web phải healthy
docker compose logs -f api ml         # log JSON có traceId (NFR-OBS-001)
docker compose down                   # dừng (giữ volume DB)
```

Sức khỏe: `GET /actuator/health` (api) = UP; `GET /health` (ml, trong mạng Docker); dashboard hiển thị trạng thái kết nối WebSocket và dịch vụ ML/LLM.

## 2. Nạp artifact (FR-ING-001, UC-05)

1. Đặt thư mục `artifacts/<run_id>/` (và `<run_id>.tar.gz` + SHA-256) vào thư mục được gắn `/artifacts`.
2. Chạy `python tools/validate_artifact.py artifacts/<run_id>` → PASS.
3. Đăng nhập ADMIN → `/admin` → Nạp artifact → chọn `run_id` (gọi `POST /api/v1/admin/imports`).
4. Theo dõi trạng thái job; thành công → artifact `active=true`, ML Service tải lại mô hình.
5. Kiểm: `python tools/check_dashboard_consistency.py` (dự kiến) khớp 100% trang So sánh (NFR-DAT-002).

Lỗi: `IMPORT_DUPLICATE` (409) → đã nạp, dùng "Kích hoạt" (`POST /admin/imports/{id}/activate`); `IMPORT_VERSION_MISMATCH` (422) → xuất lại artifact bằng pipeline đúng hợp đồng 1.0; lỗi giữa chừng → đã rollback, artifact cũ vẫn active.

Kết quả đóng băng: chỉ trưởng nhóm tạo tag `results-v1` sau `make reproduce` + `validate_artifact.py` (MAN-EXP-006). Phát hiện lỗi sau đóng băng → tạo `results-v2` kèm ghi chú, **không sửa đè**.

## 3. Luồng demo chính (CN.07.1; chọn kịch bản ở MAN-EXP-007, `docs/demo_script.md`)

1. Đăng nhập ANALYST. Mở sẵn tab: Tổng quan, Phát lại, So sánh mô hình, ATT&CK.
2. **Phát lại**: `/replay` → kịch bản T1, tốc độ 10× hoặc 100×, chế độ ONLINE → Play. Seek tới phần trăm đã chọn có cảnh báo Critical rõ.
3. **Chèn tấn công**: chọn kịch bản trong thư viện (ví dụ T1003.001), chọn host → "Chèn tấn công". Kỳ vọng cảnh báo mới chứa technique trong ≤ 5 giây ở 10× nếu được phát hiện; nếu không, sự kiện hiện "bỏ sót" (trình bày trung thực: một ca phát hiện, một ca bỏ sót).
4. **Điều tra**: Tổng quan → cảnh báo Critical (≤ 3 bấm) → drawer: log gốc, điểm từng mô hình, SHAP top-5, technique + link MITRE, diễn giải LLM (cache, đã được đọc kiểm MAN-EXP-004) + huy hiệu bám sát → Xác nhận/Đóng.
5. **So sánh mô hình**: bảng mean ± std, ROC/PR, kéo thanh ngưỡng.
6. **ATT&CK**: heatmap; chế độ Phát hiện/Bỏ sót cho T3 (cờ rò rỉ nếu có).
7. **Bắn log trực tiếp** (UC-09): chạy Log Sender (dự kiến):

```bash
python tools/log_sender.py --url http://localhost:<api-port>/api/v1/ingest \
  --token "$INGEST_TOKEN" --track W --file samples/<tệp mẫu>.json --rate 20
```

Lô ≤ 500 sự kiện, ≤ 2 MiB; gửi lại cùng lô không tạo trùng.

Giới hạn phát lại: 1 phiên chạy/người, 2/hệ thống; phiên STOPPED/FINISHED không điều khiển được nữa (tạo phiên mới); chèn tấn công chỉ track W; chỉ phát split test.

## 4. Diễn tập sự cố (NFR-REL-001, MAN-DOC-005)

| Tình huống | Thao tác | Kỳ vọng |
|---|---|---|
| ML Service chết | Trong lúc phát lại: `docker compose stop ml` | Không trang nào lỗi; cảnh báo tiếp tục với nguồn điểm `PRECOMPUTED`; biểu tượng dịch vụ báo lỗi |
| ML Service phục hồi | `docker compose start ml` | Nguồn điểm trở về `ONLINE` trong ≤ 30 giây |
| Không có điểm tính sẵn | Ingest sự kiện LIVE khi ml dừng | `UNSCORED`, thử lại đúng 1 lần sau 5 giây; không tạo cảnh báo; UI hiện "chưa chấm điểm" |
| Mất Internet / LLM lỗi | Ngắt mạng | Mọi chức năng chạy; diễn giải top-50 vẫn hiện từ cache; yêu cầu mới → `LLM_UNAVAILABLE`, vẫn hiện SHAP |
| Hết hạn mức LLM | – | `LLM_QUOTA_EXCEEDED` (429), tôn trọng Retry-After; dùng cache; đổi sang `LLM_FALLBACK_PROVIDER` nếu đã cấu hình |
| Mất WebSocket | Tắt/bật mạng trình duyệt | Client tự kết nối lại (1–2–4–8…≤ 30 giây) và tải lại REST |
| Hệ thống lỗi khi demo | – | Dùng máy thứ hai đã chạy được; phát video dự phòng (MAN-DOC-004) |

## 5. Checklist 60 phút trước trình diễn (Planning Phụ lục C.1)

- [ ] Máy demo cắm sạc; tắt thông báo, cập nhật tự động, ứng dụng chat.
- [ ] `docker compose ps`: db, ml, api, web healthy; artifact `results-v1` đang active.
- [ ] Đăng nhập sẵn ANALYST; tab mở sẵn: Tổng quan, Phát lại, So sánh mô hình, ATT&CK.
- [ ] Thử một lời gọi diễn giải LLM; lỗi mạng → xác nhận cảnh báo demo có diễn giải cache.
- [ ] Kiểm máy chiếu: độ phân giải, chế độ sáng/tối dễ nhìn (khó nhìn → chế độ sáng).
- [ ] Video dự phòng mở sẵn; USB có video và PDF.
- [ ] `log_sender.py` sẵn sàng với tệp mẫu và token ingest.

## 6. Kiểm tra trước phát hành / nộp (MAN-SYS-005 – con người ký)

```bash
gitleaks detect --source . --verbose
git ls-files | grep -E '\.(env|parquet|evtx|pt|joblib)$' || echo "OK: sạch"
grep -rI "<một phần khóa LLM>" web/dist/ && echo "LỘ KHÓA" || echo "OK"
```

- Không `.env`, `*.csv` dữ liệu thô, `*.evtx`, `*.parquet`, `*.pt` trong Git.
- Ảnh chụp/slide không lộ token, khóa, đường dẫn cá nhân.
- Phát hiện lộ: thu hồi khóa ngay, tạo lại giá trị (MAN-ACC-004), xóa khỏi lịch sử, ghi sự cố.

## 7. Tái lập thực nghiệm (NFR-REP-001) (dự kiến)

```bash
make reproduce                                  # dữ liệu thô → benchmark → mô hình → artifact → hình/bảng
python tools/verify_metrics.py artifacts/<run_id>
python tools/make_figures.py artifacts/<run_id>
```

Kỳ vọng chạy trên máy khác: metric mô hình cổ điển trùng 4 chữ số; học sâu lệch ≤ 0,01 F1. `manifest.json` ghi commit, SHA-256 dữ liệu, phiên bản thư viện, cấu hình, seed.

## 8. Lưu giữ dữ liệu (SRS 4.5) – tác vụ dọn tự động

| Dữ liệu | Giữ |
|---|---|
| Sự kiện LIVE | 7 ngày |
| Dữ liệu upload | 7 ngày hoặc tới khi người tạo/ADMIN xóa |
| Phiên phát lại | Tự hủy 2 giờ sau khi dừng |
| AuditLog | 30 ngày |
| Log vận hành | 7 ngày |
| Artifact | Suốt đồ án (bất biến) |

## 9. Xử lý sự cố theo mã lỗi

| Mã / triệu chứng | Nguyên nhân thường gặp | Xử lý |
|---|---|---|
| `DATA_SOURCE_MISSING` | Thiếu tệp hoặc checksum lệch `data/raw/CHECKSUMS.txt` | Tải lại theo `SETUP.md` §4; đối chiếu checksum với thành viên khác |
| `DATA_SCHEMA_MISMATCH` | Cột nguồn khác dự kiến | Xem cột thiếu được in; kiểm phiên bản dataset |
| `CONFIG_INVALID` | YAML sai schema / thiếu `ANON_KEY` | Sửa `configs/*.yaml` hoặc `.env` |
| `SPLIT_INFEASIBLE` | Không đủ dương ở mỗi split | Dừng; trưởng nhóm quyết (MAN-REV-006: số khối khác hoặc P2) |
| `INJECTION_TECHNIQUE_SEEN` | Technique T3 trùng train/val | Loại khỏi danh sách, cập nhật TBD-03 |
| `FEATURE_FORBIDDEN` | Cấu hình đặc trưng chứa trường cấm | Sửa danh sách đặc trưng |
| `ARTIFACT_INCOMPLETE` | Thiếu tệp DR-03 | Chạy lại bước thiếu rồi export |
| `MODEL_NOT_AVAILABLE` | Track không có mô hình trong registry | Nạp artifact đúng track |
| `ML_SERVICE_UNAVAILABLE` / nguồn điểm toàn PRECOMPUTED | ml chậm > 200 ms hoặc chết | `docker compose logs ml`; `tools/bench_predict.py` kiểm p95 |
| `AUTH_LOCKED` | Sai mật khẩu 5 lần/10 phút | Chờ 5 phút hoặc ADMIN mở khóa |
| `REPLAY_INVALID_STATE` | Lệnh sai trạng thái / quá số phiên | Dừng phiên cũ hoặc tạo phiên mới |
| Dashboard lệch `metrics.json` | Nạp sai artifact / làm tròn | `check_dashboard_consistency.py`; kiểm `run_id` active |
| Ingest 413 | Lô > 500 hoặc > 2 MiB | Chia nhỏ lô |
