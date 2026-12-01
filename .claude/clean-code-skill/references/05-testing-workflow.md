# 05. Quy trình test song song và kiểm chứng

## Nguyên tắc

Mọi code mới đi cùng test trong cùng một thay đổi: test thất bại (red) → code tối thiểu (green) → refactor. Khi không viết test trước được (khám phá thư viện, notebook Colab), viết test ngay sau bước khám phá, trước khi chuyển phần khác. Không gom test về cuối.

Tiêu chí chấp nhận của mỗi FR (dạng Cho trước – Khi – Thì) là test **bắt buộc đầu tiên**. Danh sách đầy đủ theo FR ở `local-docs/TESTING.md`. Test Case ID theo quy ước `TC-<FR>-NN` (ví dụ `TC-ING-005-01`); SRS ghi "Chưa thiết kế" cho cột này, nên khi viết test hãy cập nhật ma trận trong `local-docs/TESTING.md`.

## Tháp test theo khối

| Khối | Tầng | Công cụ | Ghi chú |
|---|---|---|---|
| pipeline | Unit hàm thuần (ECDF, metric, ensemble, window, split, dedup, inject, anonymize) | pytest, numpy.testing | Nhiều nhất; dữ liệu tổng hợp nhỏ |
| pipeline | Kiểm thử toàn vẹn (NFR-REP-002) | pytest | 4 test bắt buộc, chạy trong `make check` |
| pipeline | Bước CLI end-to-end trên fixture mini | pytest + `tmp_path` | Kiểm mã lỗi, không ghi đè kết quả cũ |
| ml-service | Unit scorer, bộ đệm chuỗi, LLM (provider giả) | pytest | Không gọi LLM thật trong test |
| ml-service | API | FastAPI `TestClient`/httpx | Nạp artifact mini tổng hợp |
| ml-service | Parity online = precomputed (sai số < 1e-6) | pytest | FR-ING-003 |
| api | Unit domain (mức độ, gom cảnh báo, state machine, CSV escaping) | JUnit 5, AssertJ | `@ParameterizedTest` |
| api | Slice web/security | `@WebMvcTest` + spring-security-test | Ma trận quyền Bảng 72 |
| api | Tích hợp DB | `@SpringBootTest` / `@DataJpaTest` + Testcontainers `postgres:16` | Không mock repository |
| api | Tích hợp ML Service | WireMock/MockWebServer giả `/predict` chậm/lỗi | FR-ING-004 |
| web | Component/hook | Vitest + React Testing Library + MSW | Trạng thái tải/rỗng/lỗi, N/A |
| web | E2E luồng demo (khuyến nghị) | Playwright | Tổng quan → chi tiết Critical ≤ 3 bấm |
| hệ thống | Hiệu năng | k6 hoặc JMeter; `tools/bench_predict.py` | NFR-PERF-001/002, theo mốc |
| hệ thống | Fault injection | `docker compose stop ml` khi phát lại | NFR-REL-001 |

## Mỗi hành vi mới cần tối thiểu

1. Một test đường chính (tiêu chí chấp nhận).
2. Một test giá trị biên (đúng bằng ngưỡng: 500 sự kiện, 2 MiB, 30 mẫu dương, AUC 0,75/0,90, khoảng gom 60 giây, 20% dòng lỗi...).
3. Một test lỗi/đầu vào không hợp lệ, kiểm đúng **mã lỗi SRS** và HTTP status.
4. Logic thời gian: điều khiển `Clock`/tham số thời gian, không `sleep`.
5. Thao tác cần idempotent (nạp artifact, ingest, chuyển trạng thái, đăng xuất): gửi hai lần, kết quả bằng một lần.
6. Logic ngẫu nhiên: cùng seed cho cùng kết quả.

## Test bắt buộc theo thành phần (rút từ SRS)

### Toàn vẹn đánh giá (NFR-REP-002 – 4/4 phải xanh)

- `test_no_forbidden_features`: danh sách đặc trưng không chứa `label`, `label_source`, `source_dataset`, `event_uid`, `EventRecordID`, `ProcessId`, `ProcessGuid`, `host_id` và các định danh tại Mục 4.6.
- `test_calibrate_does_not_read_test`: hàm calibrate/ensemble chỉ nhận dữ liệu validation (kiểm bằng chữ ký + spy/fixture test bị "đầu độc" không làm đổi τ).
- `test_split_disjoint`: khoảng thời gian train/val/test không giao nhau (LMD); host test BETH không có trong train; không cửa sổ nào trộn hai split.
- `test_injected_only_in_test`: sự kiện `label_source=injected` chỉ ở test; technique cấy không có trong train/val.

### Pipeline dữ liệu và mô hình

- Window 50/25 theo host, `is_short` + `<PAD>` khi < 50 sự kiện; mọi sự kiện thuộc ≥ 1 cửa sổ.
- Split: 60/20/20 theo thời gian; chuyển `time_blocks` (10 khối, 6/2/2) khi một split < 1% dương; `SPLIT_INFEASIBLE`.
- Normalize: `event_uid` không trùng; chạy hai lần cùng hash tệp; dòng thiếu trường bắt buộc bị loại và đếm `rejected_rows`.
- Ẩn danh: cùng khóa cùng giá trị; thiếu `ANON_KEY` → `CONFIG_INVALID`.
- ECDF: 1.001 điểm phân vị; P1 khi validation ≥ 30 dương (tối đa F1), P2 ngược lại (phân vị 99%).
- Ensemble: lưới w ∈ {0, 0,25, 0,5, 0,75, 1}, chuẩn hóa tổng 1; P2 → trọng số đều; mọi trọng số 0 → đều; điểm tính lại sai số < 1e-6.
- DeepLog: điểm cửa sổ = tỷ lệ key thực tế không nằm trong top-g (g = 9); điểm sự kiện = max các cửa sổ chứa nó.
- Metric: khớp định nghĩa Phụ lục D; N/A (không phải 0) khi mẫu số bằng 0; `tools/verify_metrics.py` tính lại từ `predictions.parquet` sai số < 1e-6.
- SHAP: tổng đóng góp + giá trị cơ sở = đầu ra mô hình, sai số < 1e-3 trên mẫu 100 sự kiện.
- Artifact: `tools/validate_artifact.py` PASS; thiếu tệp → `ARTIFACT_INCOMPLETE`, không tạo tệp nén.

### API nghiệp vụ

- Xác thực: đăng nhập đúng gọi được `/auth/me`; sai không mở phiên, không nêu trường sai; lần sai thứ 5 trong 10 phút → `AUTH_LOCKED` 5 phút; token hết hạn → 401 `AUTH_TOKEN_EXPIRED`; đăng xuất lặp idempotent.
- Ma trận quyền: một test tham số hóa duy nhất (vai trò × endpoint → 2xx/401/403); VIEWER `PATCH /alerts/{id}/status` = 403; ANALYST `POST /admin/users` = 403; token INGEST chỉ `POST /ingest`. 403 ghi audit.
- Ingest: 500 sự kiện hợp lệ → 202 `accepted=500`; lô > 500 hoặc > 2 MiB → 413 `INPUT_INVALID`; sự kiện sai schema vào `rejected[]` với chỉ số; gửi lại cùng lô không tạo bản ghi trùng; `ts` quá 24 giờ tương lai bị từ chối.
- Chấm điểm: ML chậm > 200 ms hoặc lỗi → `PRECOMPUTED`; không có điểm tính sẵn → `UNSCORED`, thử lại đúng 1 lần sau 5 giây; ML bật lại → `ONLINE` trong 30 giây.
- Cảnh báo: hai bất thường cùng host cách 30 giây → một cảnh báo; 90 giây → hai; mức độ khớp công thức với cấu hình mặc định; nâng tối thiểu HIGH theo tactic; `UNSCORED` không tạo cảnh báo; đổi cài đặt không đổi mức độ cảnh báo cũ (BR-11).
- State machine Alert/UploadJob/ReplaySession: phủ mọi cạnh, mọi lệnh từ trạng thái cuối bị từ chối với đúng mã.
- Nạp artifact: idempotent theo SHA-256 (`IMPORT_DUPLICATE` 409), sai phiên bản → 422, lỗi giữa chừng rollback và giữ artifact cũ active.
- Phát lại: chỉ split test (100% event_uid đã phát thuộc test); 1 phiên chạy/người, 2/hệ thống; inject vào track L → `REPLAY_INJECT_UNSUPPORTED`.
- Upload: tệp hợp lệ được nhận; thiếu cột `ts` bị từ chối nêu tên cột; > 20% dòng lỗi → REJECTED; xóa job → 0 sự kiện của kịch bản job; xóa job RUNNING → `JOB_INVALID_STATE`.
- CSV: số dòng = số cảnh báo; UTF-8 có BOM; ô bắt đầu `=`,`+`,`-`,`@` có tiền tố `'`; > 100.000 dòng → `EXPORT_TOO_LARGE`.
- Bảo mật đầu vào: chuỗi SQL, HTML/script, ô `=` không gây thực thi hay 500 (NFR-SEC-003).

### Web

- Mỗi trang: trạng thái tải, rỗng (có hướng dẫn), lỗi; giá trị N/A hiển thị kèm chú thích.
- Mức độ hiển thị cả màu và chữ; bộ lọc phản ánh lên URL; `alertId` trong URL mở lại drawer.
- Danh sách mô hình lấy từ API (thêm mô hình giả `lof` vào registry hiển thị mà không sửa code – NFR-MNT-001).
- WebSocket mất kết nối: backoff 1–2–4–8 giây (tối đa 30) và tải lại qua REST.
- Không render HTML từ dữ liệu log.

## Dữ liệu test

- **Không** dùng hay commit dữ liệu thô BETH/LMD/EVTX trong test. Dùng fixture tổng hợp nhỏ (vài chục sự kiện) sinh trong code hoặc tệp nhỏ tự tạo trong `tests/fixtures/`, mô phỏng đúng cột của nguồn.
- Artifact mini tổng hợp (đúng hợp đồng DR-03) dùng chung cho test api, ml-service, web (MSW).
- Builder dữ liệu test: `anEvent().onHost("h_0000abcd").at(ts).build()`, `anAlert().withStatus(NEW).build()`.

## Testcontainers (api)

```java
@TestConfiguration(proxyBeanMethods = false)
public class PostgresContainerConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>(DockerImageName.parse("postgres:16-alpine"));
    }
}
```

Image phải khớp phiên bản trong `docker-compose.yml` (PostgreSQL 16). Một cấu hình container dùng chung cho mọi test.

## Quy ước viết test

- Tên mô tả hành vi (xem file 04). Ba khối cách nhau bằng dòng trống.
- Một khái niệm một test; nhiều khẳng định chỉ khi cùng mô tả một kết quả.
- Không phụ thuộc thứ tự, không chia sẻ trạng thái, không `sleep` (dùng `Clock` giả, Awaitility cho bất đồng bộ).
- Không mock kiểu giá trị hoặc thứ đang test. Mock/fake ở ranh giới ngoài: provider LLM, ML Service (khi test api), Kaggle/GitHub (không bao giờ gọi trong test).
- Kiểm số thực bằng sai số tường minh (`pytest.approx(abs=1e-6)`, `isCloseTo(x, within(1e-6))`).

## Coverage (hướng dẫn của skill – SRS không đặt ngưỡng)

- Đo: JaCoCo (api), pytest-cov (pipeline, ml-service), Vitest coverage (web).
- Mục tiêu đề xuất cho code mới: hàm thuần nghiệp vụ (metric, ECDF, ensemble, mức độ, gom cảnh báo, state machine, phân quyền) ≥ 90% nhánh; tầng application/service ≥ 80% dòng; tổng mỗi khối ≥ 60% dòng.
- Coverage là chỉ báo, không phải mục tiêu: test phải có khẳng định có nghĩa. Không loại logic khỏi đo để lấy số; không hạ ngưỡng để qua kiểm tra.

## `make check` (NFR-MNT-002 – phải xanh trước cổng G4)

Gộp tối thiểu: `ruff check` + `ruff format --check` + `pytest` (pipeline, ml-service, gồm 4 test toàn vẹn) → `./mvnw verify` (Spotless/Checkstyle, test, JaCoCo) → `npm run lint && npm run test` (web). Nếu `Makefile` chưa có, tạo cùng thay đổi đầu tiên cần nó.

## Công cụ kiểm chứng (tools/)

| Script | Mục đích | Yêu cầu |
|---|---|---|
| `tools/verify_metrics.py` | Tính lại metric độc lập từ `predictions.parquet`, sai số < 1e-6 | FR-MDL-006 |
| `tools/validate_artifact.py` | Kiểm tồn tại, schema, nhất quán chéo artifact | FR-MDL-009 |
| `tools/check_dashboard_consistency.py` | So khớp 100% ô trang So sánh với `metrics.json` (4 chữ số) | NFR-DAT-002 |
| `tools/bench_predict.py` | p95 `/predict` lô 50 ≤ 200 ms | NFR-PERF-002 |
| `tools/sample_events.py` | Lấy 20 bản ghi/nguồn (seed 42) cho rà schema | MAN-REV-001 |
| `tools/plot_margin.py` | Histogram biên m theo kịch bản | MAN-EXP-005 |
| `tools/make_figures.py` | Sinh hình ROC/PR từ `curves/` | Mục 4.9 |

## Khi bị kẹt không viết được test

Thường là dấu hiệu thiết kế: tách thời gian/ngẫu nhiên ra tham số, tách tính toán khỏi I/O, giảm phụ thuộc, chia lớp. Không bỏ test.
