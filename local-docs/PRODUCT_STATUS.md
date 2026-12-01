# Trạng thái sản phẩm – EndpointAD Lab

> Tệp sống. **Mỗi phiên AI/thành viên cập nhật cuối phiên**: bảng FR, quyết định, rủi ro, việc tiếp theo, nhật ký phiên. Không xóa lịch sử nhật ký; thêm dòng mới ở đầu.

- Cập nhật lần cuối: **2026-12-01** (pipeline dữ liệu thật chạy được đầu-cuối; notebook Colab tự động; đẩy GitHub)
- Phiên bản yêu cầu: SRS v1.0 (24/11/2026), Planning v1.0
- Artifact đang hoạt động (`run_id`): `20261201-0617-demo000` (**dữ liệu tổng hợp**, `synthetic: true`, tạo lại 01/12 sau khi đổi đặc trưng float32) – SHA-256 `566612685072e174fc07945c7d1ea2faf6e52d0955e45ec84e34d57871cd622f`
- Tag kết quả: chưa có (`results-v1` do TN tạo ở MAN-EXP-006, chỉ sau khi chạy trên dữ liệu thật)

## 1. Tình trạng kho mã

Kho Git: GitHub `TrinhHoa-23520508/endpointad-lab` nhánh `main` (commit đầu 01/12). Đủ 4 khối + công cụ:

| Khối | Thư mục | Trạng thái | Kiểm tra |
|---|---|---|---|
| Pipeline dữ liệu | `pipeline/data`, `pipeline/common`, `configs/bench.yaml`, `configs/attack_rules.yaml` (12 luật nháp, `approved: false`), `configs/evtx_technique_map.csv` (nháp, đường dẫn thật), `scripts/fetch_datasets.py` | Xong; **build trên LMD-2023 thật + EVTX thật chạy được (90 s)**; BETH thật chưa thử (cần token Kaggle) | 33 + 10 test xanh |
| Pipeline mô hình | `pipeline/models` (+ `select.py` online_seed auto), `pipeline/xai`, `pipeline/demo.py`, `configs/exp*.yaml`, `tools/validate_artifact.py`, `verify_metrics.py`, `make_figures.py`, `model_report.py`, `pipeline/notebooks/EndpointAD_full_pipeline.ipynb` (tự động toàn bộ), `train_sequence.ipynb` | Xong; run trên 1/5 LMD thật PASS validate/verify | 36 test xanh; artifact demo tạo lại 01/12 |
| ML Service | `ml-service/` (FastAPI, Python 3.12) | Xong; đang tối ưu độ trễ `/predict` | Image build + healthy |
| API | `api/` (Spring Boot 3.4, Java 21) | Xong; đang sửa 2 lỗi (xem §8) | `mvn verify` 117 test xanh (gồm Testcontainers) |
| Web | `web/` (React 18 + TS + Vite) | Xong 11 trang | build/lint/69 test xanh; image build |
| Hạ tầng | `docker-compose.yml`, `.env.example`, `scripts/ead.ps1`, `Makefile`, `tools/log_sender.py` | Xong | `docker compose up` → 4 dịch vụ healthy |

Hợp đồng giữa các khối: `docs/contracts/*.md` + `api/src/main/resources/db/migration/V1..V3`. Quyết định phối hợp: `docs/team/COORDINATION.md`.

**Đã kiểm thử đầu-cuối trên stack Docker (30/11)**: đăng nhập → nạp artifact demo (4,9 s; 32.341 sự kiện, 217 cảnh báo, 118 diễn giải) → mọi endpoint dashboard 200 → ingest LIVE qua `log_sender.py` (chấm ONLINE, tạo cảnh báo) → phát lại T1 100× ONLINE (~100 sự kiện/s) → chèn T1003.001 → cảnh báo "injected" HIGH → xuất CSV → upload CSV (job COMPLETED nhưng toàn UNSCORED – lỗi §8).

## 2. Trạng thái FR

Ký hiệu: ⬜ chưa bắt đầu · 🟨 đang làm / chưa kiểm đủ · ✅ đạt (có test xanh) · ⛔ bị chặn · ➖ hủy.

| FR | Ưu tiên | Trạng thái | Test | Ghi chú |
|---|---|---|---|---|
| FR-AUT-001 Đăng nhập | H | ✅ | CoreApiIntegrationTest, web tests | Khóa 5 lần/10 phút |
| FR-AUT-002 Đăng xuất/hết phiên | H | ✅ | CoreApiIntegrationTest | Refresh xoay vòng, cookie HttpOnly |
| FR-AUT-003 Phân quyền | H | ✅ | CoreApiIntegrationTest (ma trận 401/403 + audit) | |
| FR-AUT-004 Quản lý tài khoản | M | ✅ | CoreApiIntegrationTest | |
| FR-DAT-001 BETH | H | 🟨 | pipeline/tests/data | Chỉ chạy trên fixture; cần MAN-DATA-001 |
| FR-DAT-002 LMD-2023 | H | 🟨 | pipeline/tests/data | Fixture; cần TBD-01; ATLASv2 chỉ là stub |
| FR-DAT-003 EVTX | H | 🟨 | pipeline/tests/data | Fixture; bảng ánh xạ nháp chờ MAN-REV |
| FR-DAT-004 Chuẩn hóa | H | ✅ | test_data_units | |
| FR-DAT-005 Ẩn danh | M | ✅ | test_data_units | Cần `ANON_KEY` thật |
| FR-DAT-006 Cửa sổ | H | 🟨 | pipeline/tests/models | Cửa sổ dựng trong pipeline.models (chuỗi nhân quả ≤ 50 key/host) |
| FR-DAT-007 Chia tập | H | ✅ | test_split_disjoint | |
| FR-DAT-008 Khử trùng lặp | H | ✅ | test_data_units | Cột `dup_in_train` |
| FR-DAT-009 Cấy T3 | H | ✅ | test_injected_only_in_test | Danh sách technique chờ TBD-03 |
| FR-DAT-010 Rò rỉ | H | ✅ | test_data_build | Kết luận synth WARN; MAN-REV-005 duyệt |
| FR-DAT-011 Datasheet | M | ✅ | test_data_build | |
| FR-MDL-001 Đặc trưng | H | ✅ | test_no_forbidden_features | |
| FR-MDL-002 Cổ điển | H | ✅ | pipeline/tests/models | iforest W yếu trên synth (AUC≈0,61) |
| FR-MDL-003 Chuỗi | H | ✅ | pipeline/tests/models | CPU; Colab notebook sẵn |
| FR-MDL-004 ECDF + ngưỡng | H | ✅ | test_calibrate_does_not_read_test | Làm tròn 9 chữ số |
| FR-MDL-005 Ensemble | H | ✅ | ensemble recompute < 1e-6 | |
| FR-MDL-006 Metric | H | ✅ | verify_metrics | |
| FR-MDL-007 Nhiều seed | H | ✅ | | 13/42/2026 |
| FR-MDL-008 Ablation | M | ✅ | | |
| FR-MDL-009 Artifact | H | ✅ | validate_artifact 16/16 | |
| FR-XAI-001 SHAP | H | ✅ | additivity trong manifest.xai | |
| FR-XAI-002 ATT&CK | H | ✅ | | Luật LOW đang dùng bản nháp (deviation ghi manifest) |
| FR-XAI-003 LLM | M | 🟨 | ml-service tests (mock) | Chưa có khóa thật (MAN-ACC-003, TBD-02); demo dùng diễn giải mẫu `template` |
| FR-XAI-004 Bám sát | M | ✅ | ml-service + api tests | |
| FR-ING-001 Nạp artifact | H | ✅ | CoreApiIntegrationTest + stack | 4,9 s |
| FR-ING-002 Ingest | H | ✅ | RealtimeFlowIntegrationTest + stack | Quá lô → 413 `PAYLOAD_TOO_LARGE` |
| FR-ING-003 Chấm điểm | H | ✅ | parity test | Độ trễ p95 đang tối ưu |
| FR-ING-004 Dự phòng | H | ✅ | MlClientTimeoutTest, EventScoringPipelineTest + diễn tập stack | Tắt ml khi phát lại → PRECOMPUTED; bật lại → ONLINE; `PendingEventSweeper` 30 s |
| FR-ING-005 Mức độ + gom | H | ✅ | SeverityAndGroupingTest | Mốc mặc định (TBD-05) |
| FR-ING-006 Thời gian thực | H | ✅ | realtime tests | Chưa đo p95 ≤ 2 s |
| FR-RPL-001 Phiên phát lại | H | ✅ | ReplayState tests + stack | |
| FR-RPL-002 Chèn tấn công | H | ✅ | stack (T1003.001 phát hiện) | |
| FR-RPL-003 Giới hạn nguồn | H | ✅ | | |
| FR-OVR-001 KPI | H | ✅ | stack | Có precision/recall |
| FR-OVR-002 Timeline | H | ✅ | stack | |
| FR-OVR-003 Phân bố/top-N | M | ✅ | stack | |
| FR-ALT-001 Danh sách | H | ✅ | CoreApiIntegrationTest | |
| FR-ALT-002 Chi tiết | H | ✅ | CoreApiIntegrationTest | |
| FR-ALT-003 Phân loại | M | ✅ | AlertRulesTest | |
| FR-ALT-004 Xuất CSV | M | ✅ | AlertRulesTest + stack | |
| FR-HST-001 Danh sách host | M | ✅ | stack | `riskScore` 0–1; SRS muốn ×100 → web nhân |
| FR-HST-002 Timeline host | M | ✅ | stack | |
| FR-CMP-001 Bảng metric | H | ✅ | stack | |
| FR-CMP-002 ROC/PR/CM | H | ✅ | stack | |
| FR-CMP-003 Thanh trượt | M | ✅ | stack | |
| FR-ATK-001 Heatmap đếm | M | ✅ | stack | |
| FR-ATK-002 Phát hiện/Bỏ sót | M | ✅ | stack | |
| FR-UPL-001 Tải lên | M | ✅ | upload tests + stack | |
| FR-UPL-002 Phân tích bất đồng bộ | M | ✅ | stack (300/300 ONLINE) | Lô upload dùng `ML_BATCH_TIMEOUT_MS` (10 s) |
| FR-UPL-003 Xem/dọn | M | ✅ | RealtimeFlowIntegrationTest | |
| FR-BEN-001 Thống kê | M | ✅ | stack | |
| FR-BEN-002 Datasheet/rò rỉ | M | ✅ | stack | |
| FR-SET-001 Ngưỡng mức độ | M | ✅ | CoreApiIntegrationTest | |
| FR-SET-002 Sáng/tối | L | 🟨 | | Có nút chuyển theme; chưa kiểm trên trình duyệt |

Tổng (sơ bộ): High 33/37 ✅ (4 🟨: DAT-001..003 cần dữ liệu thật, DAT-006) · Medium 19/20 ✅ (XAI-003 chờ khóa LLM) · Low 0/1.

## 3. Trạng thái NFR

| NFR | Trạng thái | Bằng chứng |
|---|---|---|
| NFR-PERF-001..004 | 🟨 | Nạp artifact 4,9 s; endpoint dashboard < 50 ms; `/predict` p95 chưa đạt 200 ms ổn định |
| NFR-SEC-001..003 | 🟨 | JWT HS256, BCrypt, khóa không ra trình duyệt (web dist đã kiểm); chưa chạy gitleaks |
| NFR-REL-001 | ✅ | Diễn tập 30/11: `docker compose stop ml` khi phát lại 100× → dashboard 200, `/system/status` ml DOWN, cảnh báo PRECOMPUTED; `start ml` → LIVE chấm ONLINE |
| NFR-REL-002 | ⬜ | |
| NFR-AVL-001 | ✅ | `docker compose up -d --build` → 4 dịch vụ healthy |
| NFR-USB-001..002 | 🟨 | Chưa kiểm trên trình duyệt thật |
| NFR-MNT-001..002 | 🟨 | |
| NFR-PRT-001, NFR-CMP-001 | 🟨 | Windows 11 + Docker Desktop đã chạy |
| NFR-REP-001 | 🟨 | Demo tái lập ~6 phút; dữ liệu thật chưa chạy |
| NFR-REP-002 | ✅ | 4 kiểm thử toàn vẹn xanh |
| NFR-DAT-001..002 | 🟨 | Dashboard = metrics.json (kiểm tay); chưa có `check_dashboard_consistency.py` |
| NFR-OBS-001 | ✅ | traceId mọi request, `/actuator/health` |

## 4. Quyết định TBD

Chỉ ghi khi có quyết định bằng văn bản từ trưởng nhóm. AI không tự chốt.

| ID | Trạng thái | Quyết định | Ngày / người | Nguồn |
|---|---|---|---|---|
| TBD-01 LMD-2023 hay ATLASv2 | Chưa ghi nhận | | | |
| TBD-02 Nhà cung cấp/mô hình LLM | Chưa ghi nhận | Code hỗ trợ gemini/groq/openrouter | | |
| TBD-03 Technique T3 | Chưa ghi nhận | Synth dùng: T1003.001, T1059.001, T1547.001, T1218.011, T1021.002, T1112 | | |
| TBD-04 Trang bìa | Chưa ghi nhận | | | |
| TBD-05 Mốc mức độ | Chưa ghi nhận | Mặc định 0,25/0,5/0,75 | | |
| TBD-06 Nhãn `sus` cho T2 | Chưa ghi nhận | Mặc định: giữ N/A | | |
| TBD-07 Định hướng GV | Chưa ghi nhận | | | |

## 5. Cổng chất lượng và bước thủ công

| Cổng | Hạn | Trạng thái | Ghi chú |
|---|---|---|---|
| G0–G2 | 25–26/11 | Trễ | Đạt bằng MVP 30/11 |
| G3 Đóng băng tính năng + kết quả | 29/11 | Tính năng đạt 30/11; **kết quả thật chưa có** | Cần dữ liệu thật |
| G4 Đóng băng mã | 30/11 22:00 | Chưa | |
| G5 Nộp bài | 01/12 | Chưa | |

Bước MAN còn phải làm (con người): MAN-DATA-001..005 (tải dữ liệu + giấy phép, `local-docs/DATA_GUIDE.md`), MAN-ACC-003/004 (khóa LLM, giá trị `.env` thật – `.env` hiện là bản sao `.env.example`), MAN-REV-* (duyệt `configs/attack_rules.yaml`, `evtx_technique_map.csv`, kết luận rò rỉ), MAN-EXP-006 (tag `results-v1`), chốt TBD.

## 6. Cách chạy

- MVP: `scripts\ead.ps1 setup` → `scripts\ead.ps1 demo-artifact` (≈6 phút, hoặc dùng artifact có sẵn) → `scripts\ead.ps1 up` → http://localhost:8080 → admin → Quản trị → Nạp artifact.
- Dữ liệu thật (thành viên nhóm): `local-docs/TEAM_SETUP_TRAINING_GUIDE.md` – notebook Colab `pipeline/notebooks/EndpointAD_full_pipeline.ipynb` (chỉ nhập secret) hoặc `scripts\ead.ps1 fetch-data → build-data → train → report <run_id> → import <tệp>`. Chi tiết: `DATA_GUIDE.md`, `TRAINING_GUIDE.md`.

## 7. Việc tiếp theo

1. (Tùy chọn) Lưu RF với `n_jobs=1` trong pipeline.models rồi tạo lại artifact (`/predict` RF 39 → 22 ms). `/predict` hiện p95 177 ms @100 sự kiện; API chia lô ≤ 100 (`ML_MAX_BATCH`).
2. Kiểm trình duyệt phần còn lại: đã xem Tổng quan, Cảnh báo + drawer, So sánh mô hình, ATT&CK trên Chrome với API thật (WS xanh, ML UP, không lỗi console); còn Phát lại/Upload/Quản trị qua UI, theme sáng. Lỗi nhỏ: `/attack?mode=coverage` trong URL không chọn sẵn chế độ.
3. Con người: chạy notebook Colab trên dữ liệu thật (cần KAGGLE_USERNAME/KAGGLE_KEY + ANON_KEY) – lần chạy đầy đủ đầu tiên chưa được thực hiện (máy dev 16 GB RAM không đủ cho LMD đầy đủ); đặt `.env` thật; duyệt luật ATT&CK + `evtx_technique_map.csv`.
4. Trưởng nhóm duyệt §9 #11 (chia `interleaved_blocks`) và kết quả "quá đẹp" trên T1 (§8) trước khi viết báo cáo.
5. Chưa kiểm notebook trên Colab thật (đã chạy cùng chuỗi lệnh trên máy local). BETH thật chưa tải thử.

## 8. Rủi ro / lỗi đang mở

| Rủi ro | Mức | Xử lý |
|---|---|---|
| `/predict` lô 500 ≈ 411 ms | Thấp | Đã giới hạn OMP/MKL 2 luồng (p95 177 ms @100) và API chia lô ≤ 100; dự phòng PRECOMPUTED vẫn còn |
| Kết quả mới trên dữ liệu tổng hợp | Cao | Báo cáo phải dùng dữ liệu thật; banner "DỮ LIỆU DEMO TỔNG HỢP" |
| T1 trên LMD-2023 thật "quá đẹp" (AUC-PR ≈ 1,0 với deeplog/lstm_sup/ensemble, chạy 1/5 dữ liệu) | Cao | Tấn công LMD dồn thành đợt liền nhau + nhịp thời gian khác nền; `model_report.py` cảnh báo. Phải phân tích (dedup, bỏ đặc trưng thời gian) và ghi trong báo cáo |
| `adversarial_auc` FAIL (0,996) giữa sự kiện cấy EVTX và nền LMD | Cao | Khác biệt trường rỗng (user) và nhịp thời gian giữa hai nguồn; đã bỏ placeholder "0"; còn lại chờ MAN-REV-005 |
| LMD-2023 đầy đủ cần ≥ ~20 GB RAM để huấn luyện | Trung bình | Colab High-RAM; hoặc hồ sơ `fast`; đặc trưng đã chuyển float32 |
| Drive tác giả LMD giới hạn lượt tải | Thấp | Notebook giữ `LMD-2023.rar` trong Drive `endpoint_data/raw_cache` sau lần tải đầu |

## 9. Đề xuất thay đổi / lệch SRS (chờ trưởng nhóm theo Phụ lục I.3)

| # | Vấn đề | Đề xuất / đã áp dụng cho MVP | Trạng thái |
|---|---|---|---|
| 1 | `event_uid` LIVE chưa định nghĩa | sha256("live\|host\|ts\|event_code\|process\|cmd"); client gửi 64 hex thì dùng nguyên (API_CONTRACT §0) | Áp dụng, chờ chốt |
| 2 | Cổng 8080/8081 | web 8080, api 8081, ml 8000 nội bộ | Áp dụng, chờ chốt |
| 3 | snake_case vs camelCase | DTO camelCase; `endpoint_event` snake_case | Áp dụng, chờ chốt |
| 4 | Python 3.11 (SRS) | Image ml + dev dùng 3.12 vì xgboost 3.4.1/shap 0.54.1 cần ≥ 3.12 và pickle phải đúng phiên bản | Áp dụng, chờ chốt |
| 5 | T3 chứa test T1 → trùng `event_uid` khi nạp | uid lặp ở kịch bản sau lưu là sha256(scenario\|uid) | Áp dụng |
| 6 | Điểm mô hình chuỗi = max các cửa sổ | Đổi sang nhân quả (≤ 50 key quá khứ cùng host) để online = precomputed | Áp dụng, chờ chốt |
| 7 | Quá lô ingest: SRS "INPUT_INVALID 413" | Trả `PAYLOAD_TOO_LARGE` 413 | Áp dụng, chờ chốt |
| 8 | Lô upload 5.000 dòng | 500 dòng/lô (giới hạn `/predict`) | Áp dụng |
| 9 | Luật ATT&CK LOW phải đã duyệt | Demo bật `include_draft_rules` (ghi manifest.deviations); bản thật tắt | Áp dụng cho demo |
| 10 | Rò rỉ: đặc trưng độ dài chuỗi | Bucket log2, bỏ độ dài `process_name` (với độ dài chính xác → FAIL AUC 0,92) | Chờ MAN-REV-005 |
| 11 | FR-DAT-007 chia theo thời gian không khả thi với LMD-2023 thật (mọi tấn công trong 2 ngày cuối) | Dự phòng thứ 3 `interleaved_blocks` (100 khối, 6/2/2 xen kẽ; bật trong `configs/bench.yaml`, tắt bằng `split_fallback: none`) | Áp dụng, **chờ MAN-REV-006** |
| 12 | `online_seed` cố định 42 (SRS) | `online_seed: auto` trong `exp.yaml`: chọn seed theo AUC-PR val ensemble (không nhìn test); demo giữ 42 | Áp dụng, chờ chốt |
| 13 | Ma trận đặc trưng float64 | float32 (cây vốn dùng float32; PCA chấm float64 theo lô) để LMD đầy đủ vừa RAM | Áp dụng |

## 10. Quyết định kỹ thuật đã chọn (không thuộc SRS)

| Ngày | Quyết định | Lý do |
|---|---|---|
| 29/11 | API đọc Parquet bằng DuckDB JDBC → CSV → PostgreSQL COPY | Nhanh (4,9 s), không cần Hadoop |
| 29/11 | API dùng JdbcTemplate, không JPA entity | Hai agent song song chỉ phụ thuộc lược đồ SQL |
| 29/11 | ml-service bọc `pipeline.models.runtime.TrackScorer` | Điểm online = offline tuyệt đối |
| 29/11 | Web: React Query, react-router, @stomp/stompjs, ECharts, mock layer `npm run dev:mock` | Phát triển song song không cần API |
| 30/11 | Replay: không sao chép sự kiện; cảnh báo replay là dòng mới + bảng `alert_event` | Không đụng dữ liệu artifact bất biến |
| 01/12 | Dữ liệu/artifact dùng chung qua Google Drive `endpoint_data/` (raw_cache, processed, artifacts); mã qua GitHub | Dữ liệu không được commit (BR-02); connector Drive giới hạn 10 MB nên notebook tự ghi Drive |

## 11. Nhật ký phiên (mới nhất ở trên)

| Ngày | Ai | Đã làm | FR | Còn mở |
|---|---|---|---|---|
| 2026-12-01 | Claude Code | Kiểm dữ liệu thật: LMD-2023 (Drive tác giả) + EVTX thật; sửa loader (nhãn số, cột thời gian, placeholder "0"), thêm split `interleaved_blocks`, sửa `evtx_technique_map.csv`; `online_seed: auto`; đặc trưng float32; `scripts/fetch_datasets.py`, `scripts/import_artifact.py`, `tools/model_report.py`, notebook Colab tự động, `TEAM_SETUP_TRAINING_GUIDE.md`; build LMD đầy đủ 90 s, run 1/5 dữ liệu 5,6 phút PASS; tạo lại artifact demo; commit + push GitHub | DAT-002, DAT-003, DAT-007, MDL-007/009 | Chạy notebook đầy đủ trên Colab; BETH thật; duyệt §9 #11–13; kết quả "quá đẹp" |
| 2026-11-30 | Claude Code (lead + 6 agent) | Hợp đồng, khung api, compose; 6 agent dựng pipeline-data, pipeline-models, ml-service, api-core, api-realtime, web; artifact demo; chạy stack Docker và kiểm đầu-cuối | Hầu hết FR (xem §2) | 2 lỗi realtime, độ trễ `/predict`, kiểm trình duyệt, dữ liệu thật, commit |
| 2026-11-29 | Claude Code | Đọc SRS + Planning; viết lại skill `.claude/clean-code-skill`; tạo bộ `local-docs/*.md` | – | – |
