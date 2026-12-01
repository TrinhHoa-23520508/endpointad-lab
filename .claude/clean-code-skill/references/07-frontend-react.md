# 07. Frontend: React 18 + TypeScript + Vite

Stack chốt (SRS 2.5): React 18, TypeScript, Vite, shadcn/ui (Tailwind CSS), Apache ECharts. Thư viện phụ (router, data fetching, STOMP client) chọn một lần, ghi vào `local-docs/PRODUCT_STATUS.md` mục quyết định kỹ thuật; đề xuất: React Router, TanStack Query, `@stomp/stompjs`, `openapi-typescript` để sinh kiểu, Vitest + React Testing Library + MSW.

## Trang (11 trang, Mục 5.1)

| Trang | Đường dẫn | FR |
|---|---|---|
| Đăng nhập | `/login` | FR-AUT-001 |
| Tổng quan | `/` | FR-OVR-001..003 |
| Cảnh báo (+ drawer chi tiết `?alertId=`) | `/alerts` | FR-ALT-001..004, FR-XAI-001..004 |
| Host | `/hosts`, `/hosts/:id` | FR-HST-001..002 |
| So sánh mô hình | `/models` | FR-CMP-001..003 |
| ATT&CK | `/attack` | FR-ATK-001..002 |
| Phát lại | `/replay` | FR-RPL-001..003, FR-ING-006 |
| Upload | `/upload` | FR-UPL-001..003 |
| Benchmark | `/benchmark` | FR-BEN-001..002 |
| Quản trị | `/admin` | FR-AUT-004, FR-ING-001, FR-SET-001, audit |
| Giới thiệu | `/about` | SRS 2.6 |

Ánh xạ trang → endpoint → topic ở `local-docs/FRONTEND_BACKEND_MAPPING.md`.

## Quy tắc giao diện bắt buộc

- Toàn bộ chữ tiếng Việt. Bố cục: thanh điều hướng trái; thanh trên có bộ chọn kịch bản (T1/T2/T3/LIVE/UPLOAD-*), khoảng thời gian, trạng thái kết nối thời gian thực, tài khoản.
- Mặc định tông tối kiểu SOC; có chế độ sáng/tối/theo hệ điều hành lưu trong trình duyệt (FR-SET-002, Low). ECharts đổi bảng màu theo chế độ.
- Mức độ luôn có **màu và chữ**: Critical (đỏ), High (cam), Medium (vàng), Low (xanh dương). Một component `SeverityBadge` duy nhất.
- Mọi trang có trạng thái **đang tải, rỗng (có hướng dẫn), lỗi**. Giá trị không tính được hiển thị "N/A" kèm chú thích lý do (BR-14) qua component `NaValue`; không bao giờ hiển thị 0 thay cho N/A.
- Thời gian hiển thị giờ Việt Nam (UTC+07:00), tooltip giá trị UTC. Một hàm định dạng trong `lib/`.
- Bộ lọc phản ánh lên URL (chia sẻ được); `alertId` trong URL mở lại drawer. Bộ lọc không hợp lệ → giữ bộ lọc cũ, hiện thông báo.
- Ẩn nút người dùng không đủ quyền, nhưng **không** dựa vào việc ẩn để bảo vệ (server kiểm tra). Nhận 401 → chuyển về `/login`.
- Danh sách mô hình, kịch bản, technique đọc từ API; không mã hóa cứng (NFR-MNT-001).
- Hiển thị nguồn điểm (`ONLINE`/`PRECOMPUTED`) và trạng thái `UNSCORED` bằng biểu tượng có chú thích; biểu tượng trạng thái dịch vụ ML/LLM (NFR-REL-001).
- Diễn giải LLM luôn đặt cạnh biểu đồ SHAP và kèm huy hiệu bám sát; cảnh báo "Diễn giải có thể không bám sát" khi faithfulness < 0,6 (BR-09).
- Technique có liên kết `https://attack.mitre.org/techniques/...`.
- Cảnh báo được chèn hiển thị nhãn "Tấn công được chèn"; T3 có cờ rò rỉ khi `leakage_flag=true`.

## Bảo mật frontend

- Không bí mật nào trong mã hay bundle: không khóa LLM, không token ingest, không `JWT_SECRET` (NFR-SEC-002). Kiểm: tìm chuỗi khóa trong `web/dist/` = 0 kết quả.
- Access token giữ trong bộ nhớ; refresh token là cookie HttpOnly do server đặt.
- Không render HTML từ dữ liệu log (`raw_message`, `command_line`...): không `dangerouslySetInnerHTML`. Datasheet Markdown render bằng thư viện có sanitize, không cho HTML thô.
- Frontend chỉ gọi `api` (qua `/api`, `/ws` proxy của nginx); không gọi ML Service hay LLM.

## Thời gian thực

- STOMP qua `/ws`, xác thực bằng access token trong khung CONNECT. Kênh: `/topic/events`, `/topic/alerts`, `/topic/replay/{sessionId}`, `/topic/uploads/{jobId}`.
- Mất kết nối: tự kết nối lại với backoff 1–2–4–8 giây (tối đa 30 giây), sau đó tải lại dữ liệu mới nhất qua REST.
- Cập nhật tăng dần KPI/biểu đồ; gom render (requestAnimationFrame hoặc throttle) để giữ ≥ 30 fps khi phát lại 100× (NFR-PERF-003). Biểu đồ sự kiện chạy giới hạn số điểm.

## Biểu đồ (ECharts)

- Timeline: bucket 1 phút/5 phút/1 giờ/1 ngày sao cho ≤ 500 điểm; brush/zoom cập nhật bộ lọc thời gian của trang; đánh dấu thời điểm có Critical.
- Host timeline: tối đa 5.000 điểm; lấy mẫu phải giữ mọi điểm bất thường.
- So sánh mô hình: bảng mean ± std + `n_seeds`, tô đậm tốt nhất mỗi cột, N/A kèm lý do, nêu chính sách P1/P2; ROC/PR chồng có bật/tắt mô hình, AUC trong chú giải; thanh trượt ngưỡng 0,00–1,00 bước 0,01 đọc `confusion_grid` (không gọi mô hình), vạch đánh dấu τ.
- Heatmap ATT&CK: cột tactic theo thứ tự Enterprise Matrix, màu thang log, chú giải có số; chế độ Phát hiện/Bỏ sót: xanh (Recall ≥ 0,5), vàng (0 < Recall < 0,5), đỏ (0).
- Số liệu hiển thị phải bằng `metrics.json` làm tròn 4 chữ số (NFR-DAT-002) – không tính lại metric ở frontend.

## Tiếp cận (NFR-USB-002)

- Tương phản ≥ 4,5:1 ở cả hai chế độ; mức độ không chỉ thể hiện bằng màu; mọi thành phần tương tác dùng được bằng bàn phím (drawer, bảng, slider).
- Mục tiêu dùng được: từ Tổng quan đến chi tiết một cảnh báo Critical ≤ 3 lần bấm.

## Cấu trúc code

- Component nhận props, không gọi API trực tiếp; dữ liệu qua hook trong `features/<tên>/` (ví dụ `useAlerts(filter)`).
- Component không chứa logic nghiệp vụ (không tính mức độ, không tính metric); chỉ định dạng hiển thị.
- Kiểu dữ liệu sinh từ `docs/openapi.yaml`; không `any`; `strict: true`.
- Một component một file; tên PascalCase; hook `useX`; hằng số giao diện (kích thước trang 20/50/100, tốc độ 1/10/50/100) ở một nơi.
- Trước khi API thật có: chạy với mock (Prism từ `openapi.yaml` – MAN-SYS-001, hoặc MSW).

## Test

| Thành phần | Test | Công cụ |
|---|---|---|
| Hook dữ liệu | thành công, lỗi, rỗng, tham số bộ lọc | Vitest + MSW |
| Component dùng chung | `SeverityBadge` có chữ; `NaValue` hiện lý do | RTL |
| Trang | tải/rỗng/lỗi; bộ lọc ↔ URL; ẩn nút theo vai trò | RTL + MSW |
| STOMP client | backoff 1–2–4–8–…–30, tải lại REST sau kết nối lại | Vitest fake timers |
| Luồng demo | Tổng quan → chi tiết Critical ≤ 3 bấm | Playwright (khuyến nghị) |

Không test lại logic của server ở frontend. Không snapshot test toàn trang (dễ vỡ, ít giá trị).
