# SRS Digest – EndpointAD Lab

Bản tóm tắt có cấu trúc của **SRS v1.0** (`SRS_EndpointAD_Lab.pdf`, baseline 24/11/2026) và **Planning v1.0** (`Planning_EndpointAD_Lab (1).pdf`). Mục đích: để phiên AI sau nắm đủ yêu cầu mà không phải đọc lại 160+ trang PDF.

> Khi có nghi ngờ hoặc cần câu chữ nguyên văn: **PDF thắng**. Số trang PDF ghi trong ngoặc `(SRS tr. N)` để mở đúng chỗ. Nếu phát hiện digest sai lệch PDF, sửa digest ngay.

---

## 1. Sản phẩm và mục tiêu

EndpointAD Lab là ứng dụng web chạy cục bộ bằng Docker Compose, phát hiện bất thường trong log endpoint (SRS tr. 1–2):

1. **Pipeline học máy ngoại tuyến (Python)**: gộp bộ dữ liệu công khai thành benchmark chuẩn hóa *EndpointAD-Bench*, huấn luyện/đánh giá nhiều mô hình có sẵn, tạo giải thích và ánh xạ MITRE ATT&CK, xuất artifact có phiên bản.
2. **Dịch vụ chấm điểm trực tuyến (FastAPI)** + **API nghiệp vụ (Spring Boot)**: nhận sự kiện, chấm điểm, sinh cảnh báo, đẩy thời gian thực.
3. **Dashboard (React)** 11 trang: theo dõi, điều tra, so sánh mô hình, trình diễn.

| Mục tiêu | Nội dung |
|---|---|
| G-01 | Demo dùng được, trọn luồng "log vào → phát hiện → giải thích → cảnh báo" |
| G-02 | Kết quả nghiên cứu truy vết, tái lập được (benchmark gộp, 6 mô hình + ensemble, giao thức chặt) |
| G-03 | Trung thực và an toàn: không rò rỉ train/test, không phát hành lại dữ liệu vi phạm giấy phép, không lộ khóa API |

Nhóm **không** tự thu/sinh log thô (BR-01). Đóng góp của nhóm: cách gộp dữ liệu, giao thức đánh giá, ensemble, lớp giải thích, hệ thống trực quan.

Câu hỏi nghiên cứu: **RQ1** mô hình nào tốt nhất khi đánh giá đúng; **RQ2** ensemble khác loại có hơn từng mô hình; **RQ3** có phát hiện kỹ thuật chưa thấy; **RQ4** giải thích có bám sát.

Nhu cầu (CN) truy vết: CN.01.1 danh sách cảnh báo xếp hạng/lọc; CN.01.2 tổng quan thời gian/host/mức độ; CN.02.1 phát hiện dựa hành vi; CN.02.2 đo kỹ thuật chưa thấy; CN.03.1 chuẩn hóa schema chung; CN.03.2 datasheet + script tái tạo; CN.04.1 giao thức đánh giá chặt; CN.04.2 so sánh công bằng có baseline; CN.05.1 giải thích đặc trưng; CN.05.2 diễn giải ngôn ngữ tự nhiên có kiểm soát; CN.06.1 ánh xạ ATT&CK; CN.06.2 trực quan độ phủ; CN.07.1 "bắn log" thời gian thực ổn định có dự phòng; CN.07.2 triển khai một lệnh, số liệu khớp thực nghiệm.

## 2. Phạm vi

| Trong phạm vi | Ngoài phạm vi (H.4) |
|---|---|
| Gộp BETH (Linux) + LMD-2023 (Windows Sysmon) về `endpoint_event`; cấy EVTX-ATTACK-SAMPLES vào test | Tự thu log, testbed tấn công, log từ máy thật làm dữ liệu đánh giá |
| 6 mô hình (iforest, pca, rf, xgb, deeplog, lstm_sup) + ensemble | Huấn luyện/fine-tune LLM, LogBERT/NeuralLog, provenance graph (Kairos, MAGIC, Flash, DARPA TC/OpTC) |
| SHAP, ánh xạ ATT&CK, diễn giải LLM top-k | LLM làm bộ phát hiện chính; tự động phản ứng/chặn |
| Chấm điểm qua API, phát lại test thời gian thực, dashboard 11 trang | Agent cài trên máy người dùng, SIEM/EDR sản xuất, đa tenant, tương quan mạng–host |
| 3 vai trò ADMIN/ANALYST/VIEWER, tài khoản tạo sẵn | Tự đăng ký, xác minh email, SSO, ứng dụng di động |

Thứ tự ưu tiên khi khác biệt: quyết định đã phê duyệt trong SRS → yêu cầu của người yêu cầu → thiết kế kỹ thuật → trao đổi chưa cập nhật. Góp ý giảng viên đưa vào qua Phụ lục I.3, không áp dụng ngầm.

## 3. Công nghệ, môi trường, ràng buộc (SRS 2.4–2.7)

- API: **Java 21, Spring Boot 3.x** (Web, Security, Data JPA, WebSocket/STOMP, Flyway). ML Service: **Python 3.11, FastAPI**. Frontend: **React 18 + TypeScript + Vite, shadcn/ui (Tailwind), Apache ECharts**. DB: **PostgreSQL 16**. Đóng gói: **Docker Compose**.
- Thư viện ML: scikit-learn, PyOD, XGBoost, PyTorch, SHAP, drain3, python-evtx, pandas/pyarrow. Phiên bản cố định trong `requirements.txt`, `pom.xml`, `package-lock.json` và ghi vào `manifest.json`.
- Máy demo: ≥ 4 nhân, 16 GiB RAM, 20 GiB trống, không cần GPU. Trình duyệt Chrome/Edge/Firefox (2 bản gần nhất), ≥ 1366×768, demo 1920×1080. Deep learning có thể huấn luyện trên Colab GPU.
- Mất Internet: mọi chức năng trừ diễn giải LLM mới vẫn chạy.
- Ràng buộc: chỉ dữ liệu công khai; không commit dữ liệu thô; nhãn/metadata không làm đặc trưng; ngưỡng chỉ chọn trên validation; chia theo thời gian/host; số liệu dashboard từ artifact đóng băng; chấm điểm trực tuyến có dự phòng; bí mật chỉ trong `.env` phía server; toàn bộ High xong trước **22:00 30/11/2026 (G4)**.
- Tài liệu người dùng bắt buộc: `README.md` (cài đặt, `.env`, `docker compose up`, tài khoản mặc định, nạp artifact), `pipeline/README.md`, OpenAPI tại `/swagger-ui.html` (spec `/v3/api-docs`), `datasheet.md`, trang `/about` giải thích điểm, mức độ, ngưỡng, metric, giới hạn dữ liệu cấy. Phải nói rõ: điểm bất thường là xếp hạng tương đối, không phải xác suất bị tấn công; diễn giải LLM có thể sai, luôn đối chiếu SHAP.
- Giả định: A1 BETH tải được từ Kaggle; A2 LMD-2023 tải được từ kho tác giả, nếu không dùng ATLASv2 (TBD-01); A3 EVTX-ATTACK-SAMPLES theo GPL-3.0, chỉ phân phối script; A4 nhà cung cấp LLM có thể đổi tên mô hình/quota/API → cấu hình qua env và chạy được khi không có LLM; A5 mẫu cấy có thể để lại dấu hiệu nguồn → FR-DAT-010.

## 4. Tác nhân và vai trò (SRS 2.3)

| Tác nhân | Quyền |
|---|---|
| Khách | Chỉ trang đăng nhập và `/actuator/health` |
| VIEWER | Chỉ đọc các trang dashboard; không cập nhật cảnh báo, không phát lại, không upload, không xuất |
| ANALYST | Đọc mọi dữ liệu nghiệp vụ; đổi trạng thái cảnh báo; xuất CSV; yêu cầu diễn giải LLM; phát lại + chèn tấn công; upload, xem/xóa job của mình. Không quản lý tài khoản, không nạp artifact, không đổi cài đặt |
| ADMIN | Mọi quyền ANALYST + quản lý tài khoản, nạp artifact, cài đặt, xem audit |
| INGEST (token) | Chỉ `POST /api/v1/ingest` (Log Sender: `log_sender.py` hoặc client bất kỳ) |
| RESEARCHER | Chạy pipeline CLI ngoài hệ thống web; mọi thao tác ghi vào `manifest.json` |
| ML Service | Nội bộ mạng Docker; chỉ nhận yêu cầu từ API; không truy cập DB |
| Nhà cung cấp LLM | HTTPS; mặc định Gemini API, dự phòng Groq/OpenRouter (TBD-02); chỉ nhận dữ liệu đã ẩn danh |

## 5. Danh mục yêu cầu chức năng (58 FR: 37 High, 20 Medium, 1 Low)

Ký hiệu ưu tiên: **H** High (cốt lõi, 100% phải đạt), **M** Medium (≥ 80% phải đạt), **L** Low.

### 5.1 AUT – Xác thực và phân quyền (SRS tr. 14–19)

| ID | Ưu tiên | Nội dung chốt | Lỗi/ngoại lệ |
|---|---|---|---|
| FR-AUT-001 Đăng nhập | H | So khớp băm mật khẩu; access token JWT HS256 60 phút + refresh token cookie HttpOnly 24 giờ; tên 3–32 ký tự `[a-z0-9._-]`, mật khẩu 10–128 có chữ và số | `AUTH_INVALID_CREDENTIALS` (không nêu trường sai); sai 5 lần/10 phút → khóa 5 phút `AUTH_LOCKED` 423 |
| FR-AUT-002 Đăng xuất/hết phiên | H | Thu hồi refresh token; từ chối access token hết hạn/refresh token đã thu hồi; giao diện về `/login` khi 401 | `AUTH_TOKEN_EXPIRED` 401; đăng xuất lặp idempotent |
| FR-AUT-003 Phân quyền | H | Kiểm tra vai trò phía server mọi endpoint theo Bảng 72 | `ACCESS_DENIED` 403 + audit; UI ẩn nút nhưng không dựa vào đó |
| FR-AUT-004 Quản lý tài khoản | M | ADMIN tạo, gán vai trò, khóa/mở, đặt lại mật khẩu; tự tạo 3 tài khoản seed từ env khi DB chưa có user | Trùng tên `INPUT_INVALID`; tự khóa mình/xóa ADMIN cuối `ACCESS_DENIED`; mỗi thao tác có audit |

### 5.2 DAT – Thu nhận và chuẩn hóa dữ liệu (pipeline, `pipeline.data`; SRS tr. 19–33)

Mọi bước chạy lại bằng `python -m pipeline.data build --config configs/bench.yaml`, cùng seed cùng kết quả. Thiếu nguồn/sai cấu trúc → dừng có mã lỗi, không ghi đè benchmark cũ. Đầu ra Parquet ở `data/processed/`.

| ID | Ưu tiên | Nội dung chốt | Đầu ra / lỗi |
|---|---|---|---|
| FR-DAT-001 BETH | H | Đọc 3 tệp `labelled_{training,validation,testing}_data.csv` (cột: timestamp, processId, threadId, parentProcessId, userId, mountNamespace, processName, hostName, eventId, eventName, stackAddresses, argsNum, returnValue, args, sus, evil); giữ split gốc theo host | `beth_raw.parquet` (`split`, `label=evil`, `label_sus=sus`); `DATA_SOURCE_MISSING`/`DATA_SCHEMA_MISMATCH` |
| FR-DAT-002 LMD-2023 | H | CSV gán nhãn (~1,75 triệu sự kiện, 93 cột); Normal→0, EoRS/EoHT→1, giữ `label_class`; khớp số công bố ±1% (Normal 1.611.637; EoRS 110.746; EoHT 30.507) hoặc giải thích | `lmd_raw.parquet`; nếu TBD-01 = ATLASv2: `ingest --source atlasv2 --scenario s1`, cùng hợp đồng đầu ra |
| FR-DAT-003 EVTX | H | Chuyển `.evtx` đã chọn; chỉ kênh Sysmon có Event ID xuất hiện trong LMD-2023; gắn technique theo `configs/evtx_technique_map.csv` đã duyệt | `evtx_attack.parquet` (`attack_technique`, `attack_tactic`, `sample_file`); tệp lỗi → bỏ qua, in tên |
| FR-DAT-004 Chuẩn hóa | H | Ánh xạ về `endpoint_event` (§9.1); UTC ms; `event_uid` = SHA-256(nguồn, tệp, vị trí dòng) | `endpoint_event.parquet` phân vùng theo `source_dataset`; thiếu trường bắt buộc → loại, đếm `rejected_rows` (≤ 0,5%/nguồn hoặc giải thích); chạy 2 lần cùng hash |
| FR-DAT-005 Ẩn danh | M | `host_id`, `user` → HMAC-SHA-256 với `ANON_KEY`, rút 8 hex, tiền tố `h_`/`u_`; không lưu bảng ngược | Thiếu `ANON_KEY` → `CONFIG_INVALID` |
| FR-DAT-006 Cửa sổ | H | Sắp (host_id, ts, event_uid); cửa sổ 50, bước 25 trong từng host; nhãn 1 nếu chứa ≥ 1 sự kiện nhãn 1 | `windows.parquet` (window_id, host_id, event_uids[], keys[], label, split); < 50 sự kiện → cửa sổ đệm `<PAD>`, `is_short=true`; không cửa sổ trộn split |
| FR-DAT-007 Chia tập | H | BETH giữ split theo host; LMD theo thời gian 60/20/20; split < 1% tổng dương → khối thời gian (10 khối, 6/2/2); `split.policy ∈ {host_original, chronological, time_blocks}` | `split_report.json`; `SPLIT_INFEASIBLE` → chờ MAN-REV-006 |
| FR-DAT-008 Khử trùng lặp | H | `dup_in_train=true` cho mẫu test trùng train; khóa sự kiện = SHA-1 trường đặc trưng chuẩn hóa (không ts, không định danh); khóa cửa sổ = SHA-1 `keys[]` | Metric có hai biến thể `full` và `dedup` |
| FR-DAT-009 Cấy T3 | H | Chèn chuỗi FR-DAT-003 vào test LMD: dời thời gian (seed) giữ khoảng cách tương đối, thay host/user bằng host/user có trong test, `label=1`, `label_source=injected`; mặc định 3 lần/technique; cần TBD-03 | `test_T3.parquet`; technique đã có trong train/val (T1210, T1550.*) → `INJECTION_TECHNIQUE_SEEN` |
| FR-DAT-010 Rò rỉ | H | Bộ phân loại cấy vs benign trên đặc trưng phi nội dung (mẫu null 20 trường, độ dài chuỗi, Δt tới sự kiện trước cùng host, giờ trong ngày), 5-fold CV | `leakage_report.json` (AUC mean ± std, top đặc trưng, kết luận): ≤ 0,75 PASS; 0,75–0,90 WARN; > 0,90 FAIL → giảm thiểu, chạy lại; vẫn FAIL → `leakage_flag=true` (MAN-REV-005) |
| FR-DAT-011 Datasheet | M | `datasheet.md`, `bench_stats.json`: nguồn, giấy phép, URL, checksum, số sự kiện theo nguồn/split/nhãn/event_category, tỷ lệ trùng, chính sách chia, kết quả rò rỉ, ánh xạ ATT&CK, giới hạn | Mọi số sinh tự động; thiếu → "N/A" |

### 5.3 MDL – Huấn luyện và đánh giá (`pipeline.models`; SRS tr. 33–45)

Lệnh: `python -m pipeline.models run --config configs/exp.yaml`. Mô hình lỗi/không đủ điều kiện → N/A kèm lý do, mô hình khác tiếp tục.

**Ba kịch bản** (Bảng 24):

| Mã | Dữ liệu | Chia tập / ngưỡng | Câu hỏi |
|---|---|---|---|
| T1 | Track W: LMD-2023 | Theo thời gian 60/20/20 (hoặc khối); P1 | RQ1, RQ2 |
| T2 | Track L: BETH | Split gốc theo host (test là host chưa thấy); P2; mô hình có giám sát N/A | Tổng quát hóa sang host Linux chưa thấy |
| T3 | Track W: test T1 ∪ mẫu cấy EVTX | Dùng nguyên mô hình và ngưỡng T1 | RQ3 (heatmap Phát hiện/Bỏ sót) |

**Mô hình và siêu tham số mặc định** (Bảng 23):

| Mô hình | Loại | Siêu tham số |
|---|---|---|
| `iforest` | Không giám sát | n_estimators=200, max_samples=256, contamination='auto' |
| `pca` | Không giám sát | 95% phương sai; điểm = sai số tái tạo bình phương; StandardScaler |
| `rf` | Có giám sát | n_estimators=300, class_weight='balanced_subsample', min_samples_leaf=2 |
| `xgb` | Có giám sát | n_estimators=400, max_depth=6, learning_rate=0.1, subsample=0.8, scale_pos_weight=âm/dương, tree_method='hist' |
| `deeplog` | Bán giám sát (chỉ dữ liệu bình thường) | Embedding 32, LSTM 2 lớp 64, h=10, g=9, batch 1.024, Adam 1e-3, ≤ 10 epoch |
| `lstm_sup` | Có giám sát (kiểu LogRobust) | Embedding 32, BiLSTM 64 + attention, cửa sổ 50, BCE pos_weight, batch 256, Adam 1e-3, ≤ 10 epoch, dừng sớm 3 epoch |
| `ensemble` | Kết hợp | Trung bình có trọng số điểm ECDF; lưới trọng số FR-MDL-005 |

**Áp dụng theo kịch bản** (Bảng 106): không giám sát – T1 có, T2 có (P2), T3 dùng τ T1; có giám sát (rf, xgb, lstm_sup) – T1 có, T2 N/A `NO_POSITIVE_IN_TRAIN`, T3 có; DeepLog – train chỉ cửa sổ nhãn 0; ensemble – T1 lưới trọng số, T2 trọng số đều, T3 trọng số T1; SHAP – XGBoost (T1, T3), Isolation Forest (T2); Recall theo technique – chỉ T3; LLM – top-50 cảnh báo điểm cao nhất mỗi kịch bản.

| ID | Ưu tiên | Nội dung chốt | Kiểm chứng / lỗi |
|---|---|---|---|
| FR-MDL-001 Đặc trưng | H | Chỉ fit trên train: (a) đặc trưng bảng; (b) TF-IDF n-gram ký tự 3–5 của `command_line`, 500 chiều; (c) độ hiếm cặp cha→con và `process_name` (log tần suất train); (d) log key = (`event_code`, `process_name` top-200 train, ngược lại `OTHER`) | `feature_pipeline.joblib`; danh sách đặc trưng vào `manifest.json`; trường cấm → `FEATURE_FORBIDDEN` |
| FR-MDL-002 Cổ điển | H | iforest, pca (chỉ train), rf, xgb (nhãn train) | `.joblib`, thời gian huấn luyện; T2 rf/xgb N/A `NO_POSITIVE_IN_TRAIN` |
| FR-MDL-003 Chuỗi | H | DeepLog (dự đoán key kế, h=10, top-g=9, chỉ cửa sổ train nhãn 0); lstm_sup (BiLSTM + attention, cửa sổ 50); dừng sớm theo AUC-PR val, ≤ 10 epoch | `.pt`, từ điển key; điểm DeepLog cửa sổ = tỷ lệ key thực tế ngoài top-g; điểm sự kiện = max các cửa sổ chứa nó; > 30 phút/seed → `TIMEOUT`, dùng checkpoint tốt nhất |
| FR-MDL-004 ECDF + ngưỡng | H | ECDF điểm validation (bảng 1.001 phân vị) → [0,1]; P1 (val ≥ 30 dương): τ tối đa F1; P2: τ = phân vị 99% (FPR 1%) | τ + chính sách mỗi (kịch bản, mô hình, seed); T3 dùng τ T1; calibrate không đọc test |
| FR-MDL-005 Ensemble | H | Trung bình có trọng số điểm chuẩn hóa mô hình khả dụng; P1: lưới w ∈ {0; 0,25; 0,5; 0,75; 1} (tổng 1) tối đa AUC-PR val; P2: trọng số đều | Mô hình N/A loại khỏi lưới; mọi w = 0 → đều; điểm tính lại sai số < 1e-6 |
| FR-MDL-006 Metric | H | Mỗi (kịch bản, mô hình, seed, full/dedup): Precision, Recall, F1, FPR, Specificity, AUC-ROC, AUC-PR, Precision@100, thời gian train, suy luận/1.000 mẫu; T3 thêm Recall theo technique; ROC, PR, ma trận nhầm lẫn tại 101 ngưỡng 0,00–1,00 | `metrics.json`, `curves/*.csv`, `confusion_grid.csv`; mẫu số 0 → N/A; `tools/verify_metrics.py` sai số < 1e-6 |
| FR-MDL-007 Nhiều seed | H | Seed {13, 42, 2026}; mean ± std; trực tuyến dùng seed 42 | Khóa `aggregate`; seed lỗi → tổng hợp phần còn lại, ghi `n_seeds` |
| FR-MDL-008 Ablation | M | Từng mô hình, ensemble đều, ensemble tối ưu, leave-one-out, trên T1 và T3 | `ablation.json` |
| FR-MDL-009 Artifact | H | `artifacts/<run_id>/` theo DR-03 + `manifest.json` + `model_registry.json` | `<run_id>.tar.gz` + SHA-256; thiếu tệp → `ARTIFACT_INCOMPLETE`; `validate_artifact.py` PASS; ML Service khởi động chỉ với thư mục artifact |

### 5.4 XAI – Giải thích và ATT&CK (SRS tr. 45–51)

| ID | Ưu tiên | Nội dung chốt | Kiểm chứng / lỗi |
|---|---|---|---|
| FR-XAI-001 SHAP top-5 | H | TreeSHAP XGBoost (T1, T3), Isolation Forest (T2); top-5 theo \|đóng góp\| (tên đọc được, giá trị, đóng góp có dấu) cho sự kiện vượt τens | `shap_topk.parquet` / JSON 5 phần tử; tổng SHAP + base = đầu ra, sai số < 1e-3 (mẫu 100); tên tiếng Việt từ `feature_labels.vi.json`; không có → `explanation_status=N/A` |
| FR-XAI-002 ATT&CK | H | ≤ 3 technique ứng viên theo ưu tiên: (1) nhãn cấy HIGH; (2) nhãn gốc LMD (EoRS→T1210; EoHT→T1550.002, T1550.003) MEDIUM; (3) `configs/attack_rules.yaml` đã duyệt LOW; không khớp → UNKNOWN | `attack_candidates[]` (technique_id, name, tactic, confidence, source); technique ngoài catalog → loại + cảnh báo; luôn có link attack.mitre.org; ví dụ luật: Event ID 10 truy cập lsass.exe → T1003.001 LOW |
| FR-XAI-003 LLM | M | Diễn giải tiếng Việt; prompt có phiên bản; đầu vào chỉ trường đã ẩn danh, top-5 SHAP, technique, điểm; JSON `{summary, reasons[], suggested_actions[], cited_features[]}`; precompute top-50/kịch bản, theo yêu cầu cho cảnh báo khác; cache `(alert_id, prompt_version, llm_model)` | Lỗi/quota/> 20 giây → `LLM_UNAVAILABLE`/`LLM_QUOTA_EXCEEDED`, vẫn hiện SHAP, thử lại tự động ≤ 1; sai schema → `LLM_OUTPUT_INVALID` không lưu; top-50 hiển thị không gọi mạng; ≤ 10 lần gọi mới/phút/người; khóa không lộ ra trình duyệt. Quy tắc trường: input ≤ 4.000 token, summary ≤ 120 từ, temperature 0,2 |
| FR-XAI-004 Bám sát | M | faithfulness = \|cited ∩ top-5 SHAP\| / \|cited\|; < 0,6 → nhãn "Diễn giải có thể không bám sát" | cited rỗng → 0 + nhãn; báo cáo trung bình và phân bố trên top-50 |

### 5.5 ING – Tiếp nhận và chấm điểm (toàn bộ High; SRS tr. 51–58)

| ID | Nội dung chốt | Kiểm chứng / lỗi |
|---|---|---|
| FR-ING-001 Nạp artifact | ADMIN nạp thư mục artifact hợp lệ bằng job `POST /api/v1/admin/imports`; idempotent theo SHA-256; chỉ đặt active khi nạp thành công toàn bộ | `ArtifactImport` (trạng thái, số bản ghi theo bảng); trùng `IMPORT_DUPLICATE` 409; phiên bản khác 1.0 `IMPORT_VERSION_MISMATCH` 422; lỗi giữa chừng rollback, giữ artifact cũ; sau nạp, trang So sánh = `metrics.json` |
| FR-ING-002 Ingest | `POST /api/v1/ingest`, header `X-Ingest-Token`, body `{track, events[]}`, lô 1–500 sự kiện, ≤ 2 MiB; kiểm từng sự kiện; lưu hợp lệ với `scenario=LIVE`; `ts` không quá 24 giờ tương lai | 202 `{accepted, rejected[], event_uids[]}`; token sai 401; quá lô/kích thước `INPUT_INVALID` 413; sự kiện sai → `rejected[]` (chỉ số + lý do); `event_uid` đã có → bỏ qua (idempotent) |
| FR-ING-003 Chấm điểm | Gửi lô tới ML `POST /predict`; trả điểm chuẩn hóa từng mô hình, ensemble, nhãn theo τens, top-5 SHAP; dùng đúng biến đổi/ECDF/trọng số/ngưỡng artifact active; mô hình chuỗi: bộ đệm 50 key theo host, DeepLog cần ≥ 10, lstm_sup cần 50, chưa đủ → loại khỏi ensemble và chuẩn hóa lại trọng số | Track không mô hình `MODEL_NOT_AVAILABLE` 422; điểm trực tuyến mô hình bảng = `predictions.parquet` sai số < 1e-6 |
| FR-ING-004 Dự phòng | ML không phản hồi trong **200 ms**/lô hoặc lỗi → điểm tính sẵn theo `event_uid`, `score_source=PRECOMPUTED`; không có → `score_status=UNSCORED`, thử lại đúng 1 lần sau 5 giây | Tắt container ml khi phát lại: dashboard vẫn có cảnh báo PRECOMPUTED; bật lại → ONLINE trong 30 giây |
| FR-ING-005 Mức độ + gom | Bất thường khi s ≥ τens; m = (s − τens)/(1 − τens); Low (m < 0,25), Medium (< 0,5), High (< 0,75), Critical (≥ 0,75); nâng tối thiểu High khi có technique HIGH thuộc tactic Credential Access hoặc Lateral Movement; bất thường liên tiếp cùng host cách ≤ 60 giây gom một cảnh báo | `Alert` (host_id, first_ts, last_ts, event_count, max_score, severity, techniques[], status=NEW); UNSCORED không tạo cảnh báo; 30 giây → 1 cảnh báo, 90 giây → 2 |
| FR-ING-006 Thời gian thực | STOMP: `/topic/events` (≤ 4 lần/giây), `/topic/alerts`, `/topic/replay/{sessionId}` cho người đã xác thực | Mất kết nối: client backoff 1–2–4–8 giây (≤ 30) + tải lại REST; cảnh báo mới hiện trong **2 giây** (p95) |

### 5.6 RPL – Phát lại và chèn tấn công (toàn bộ High; SRS tr. 58–62)

| ID | Nội dung chốt | Kiểm chứng / lỗi |
|---|---|---|
| FR-RPL-001 Phiên phát lại | ANALYST tạo phiên kịch bản T1/T2/T3, tốc độ {1, 10, 50, 100}×, chế độ {ONLINE, PRECOMPUTED}; Play, Pause, Stop, Seek (%), đổi tốc độ; phát theo Δt/tốc độ vào luồng FR-ING-003..006 | 100× ≥ 100 sự kiện/giây; Pause ≤ 1 giây; Seek 50% → sự kiện gần nhất; lệnh sai `REPLAY_INVALID_STATE` 409; tối đa 1 phiên chạy/người, 2/hệ thống |
| FR-RPL-002 Chèn tấn công | Chọn kịch bản trong thư viện tấn công (`attack_library.json`, chuỗi cấy T3, mỗi chuỗi một technique), chèn vào phiên track W đang PLAYING/PAUSED, dời thời gian về thời điểm mô phỏng hiện tại, thay host bằng host người dùng chọn | `label_source=injected_live`; cảnh báo nhãn "Tấn công được chèn"; T1003.001 ở 10× → cảnh báo trong 5 giây nếu phát hiện, không thì hiện "bỏ sót" trên dòng thời gian; track L → `REPLAY_INJECT_UNSUPPORTED` 422 |
| FR-RPL-003 Giới hạn nguồn | Chỉ phát sự kiện `split=test` của artifact active | Split khác → `REPLAY_SOURCE_FORBIDDEN` 403; 100% event_uid đã phát thuộc test |

### 5.7 Dashboard (SRS tr. 62–87)

| ID | Ưu tiên | Nội dung chốt | Kiểm chứng |
|---|---|---|---|
| FR-OVR-001 KPI | H | Tổng sự kiện, số + % bất thường, số cảnh báo theo trạng thái, số host; kịch bản có nhãn: Precision, Recall ensemble tại τens | Khớp đếm DB; P/R khớp `metrics.json`; N/A có chú thích; rỗng có hướng dẫn |
| FR-OVR-002 Timeline | H | Sự kiện và bất thường theo bucket 1 phút/5 phút/1 giờ/1 ngày (≤ 500 điểm, tự tăng bucket); brush/zoom; đánh dấu Critical | Kéo chọn cập nhật KPI và top-N |
| FR-OVR-003 Phân bố/top-N | M | Donut theo mức độ, top-5 host theo điểm rủi ro, top-5 technique, 10 cảnh báo mới nhất | Bấm T1003.001 mở Cảnh báo đã lọc |
| FR-ALT-001 Danh sách | H | Phân trang 20/50/100; sắp theo thời gian/điểm; lọc kịch bản, thời gian, host, mức độ, trạng thái, technique, mô hình đóng góp lớn nhất, nguồn điểm; tìm toàn văn `process_name`/`command_line`; cột: thời gian, host, mức độ (màu + chữ), điểm, số sự kiện, technique, trạng thái, nguồn điểm; bộ lọc trên URL | "Critical + T1003.001" chỉ trả cảnh báo thỏa cả hai; 1 triệu sự kiện đạt NFR-PERF-001; lọc sai `INPUT_INVALID` giữ bộ lọc cũ |
| FR-ALT-002 Chi tiết | H | Drawer: sự kiện thành phần (trường chuẩn hóa + `raw_message`), điểm từng mô hình + ensemble, SHAP top-5, technique + tin cậy + link MITRE, diễn giải LLM + huy hiệu bám sát, 10 sự kiện trước/sau cùng host, nhãn thật nếu có; URL có `alertId` | Tổng quan → Critical ≤ 3 bấm; phần tử thiếu → N/A có lý do; `NOT_FOUND` |
| FR-ALT-003 Phân loại | M | ANALYST/ADMIN chuyển trạng thái theo §6.1, ghi chú ≤ 500 ký tự, hàng loạt ≤ 100; audit người/thời điểm/cũ/mới; phát `/topic/alerts` | NEW→ACK→RESOLVED ok; RESOLVED→NEW bị từ chối `ALERT_INVALID_STATE`; VIEWER 403 |
| FR-ALT-004 Xuất CSV | M | Theo bộ lọc hiện tại, UTF-8 có BOM, ≤ 100.000 dòng; ô bắt đầu `=`,`+`,`-`,`@` thêm tiền tố `'`; tên `alerts_<scenario>_<yyyyMMddHHmm>.csv`; cột theo §9.5 | Số dòng = số cảnh báo; mở đúng tiếng Việt trong Excel; vượt → `EXPORT_TOO_LARGE` 413 |
| FR-HST-001 Danh sách host | M | Host (đã ẩn danh), HĐH, số sự kiện, số cảnh báo mở, mức độ cao nhất, lần thấy gần nhất, điểm rủi ro = round(100 × max điểm ensemble trong khoảng); sắp mọi cột | Điểm khớp công thức; bấm host mở timeline |
| FR-HST-002 Timeline host | M | Scatter điểm ensemble theo thời gian, màu theo mức độ + danh sách cảnh báo của host; ≤ 5.000 điểm, lấy mẫu giữ mọi điểm bất thường | `NOT_FOUND` |
| FR-CMP-001 Bảng metric | H | Hàng = mô hình, cột = Precision, Recall, F1, FPR, AUC-ROC, AUC-PR, P@100, thời gian train, suy luận/1.000; mean ± std + n_seeds; tô đậm tốt nhất; N/A có lý do; nêu P1/P2; chọn kịch bản + biến thể full/dedup | Khớp `metrics.json` 4 chữ số |
| FR-CMP-002 ROC/PR/CM | H | ROC, PR chồng, bật/tắt mô hình, AUC trong chú giải; ma trận nhầm lẫn mỗi mô hình tại τ | AUC khớp `metrics.json` |
| FR-CMP-003 Thanh trượt | M | 0,00–1,00 bước 0,01; cập nhật CM, P, R, F1, FPR từ `confusion_grid.csv` không gọi mô hình; vạch τ | Tại τ (làm tròn lưới) khớp CM của FR-CMP-002 |
| FR-ATK-001 Heatmap đếm | M | Cột tactic theo Enterprise Matrix; ô technique có ≥ 1 cảnh báo (tin cậy ≥ MEDIUM); màu thang log; tooltip mã, tên, tactic, số | Bấm T1059.001 mở Cảnh báo lọc, số dòng = số trong ô; rỗng có giải thích |
| FR-ATK-002 Phát hiện/Bỏ sót T3 | M | Mỗi technique cấy: Recall ensemble; xanh ≥ 0,5, vàng 0 < R < 0,5, đỏ 0; cờ khi `leakage_flag=true`; số phát hiện/tổng | Khớp `metrics.json` khóa `per_technique` |
| FR-UPL-001 Tải lên | M | CSV UTF-8 (BOM hoặc không), phẩy, ≤ 50 MiB, ≤ 200.000 dòng, đủ cột bắt buộc (§9.3); track W/L hoặc tự nhận theo `os_family`; lỗi theo dòng (≤ 100 dòng đầu) | `UPLOAD_TOO_LARGE` 413; `UPLOAD_SCHEMA_INVALID` 422; > 20% dòng lỗi → REJECTED, ngược lại bỏ dòng lỗi; `samples/upload_valid.csv` được nhận; thiếu `ts` bị từ chối nêu tên cột |
| FR-UPL-002 Phân tích bất đồng bộ | M | Chấm theo lô 5.000 dòng qua ML; tiến độ ≥ mỗi 2 giây; tạo cảnh báo theo FR-ING-005; kết quả kịch bản `UPLOAD-<jobId>` | ML lỗi 3 lần liên tiếp → FAILED, giữ phần đã chấm; 200.000 dòng ≤ 5 phút |
| FR-UPL-003 Xem/dọn | M | Liệt kê job của người dùng, mở kết quả trên Tổng quan/Cảnh báo; tự xóa sau 7 ngày hoặc khi người tạo/ADMIN xóa | Xóa job RUNNING `JOB_INVALID_STATE` 409; sau xóa truy vấn kịch bản job = 0 dòng |
| FR-BEN-001 Thống kê | M | Mỗi nguồn: giấy phép, URL, số sự kiện, tỷ lệ dương, phân bố event_category, số host; mỗi kịch bản: kích thước, tỷ lệ dương train/val/test, khoảng thời gian, tỷ lệ trùng | Khớp `bench_stats.json`; thiếu → N/A |
| FR-BEN-002 Datasheet/rò rỉ | M | Render `datasheet.md`; kết luận PASS/WARN/FAIL, AUC ± std, top đặc trưng; bảng tệp mẫu → technique | Khớp `leakage_report.json` |
| FR-SET-001 Ngưỡng mức độ | M | ADMIN chỉnh b1/b2/b3 (mặc định 0,25/0,5/0,75; 0 < b1 < b2 < b3 < 1) và khoảng gom (mặc định 60 giây, 10–600) | Áp cho cảnh báo tạo sau khi lưu; đổi b3 = 0,6 → cảnh báo mới m = 0,65 là Critical, cảnh báo cũ không đổi; vi phạm `INPUT_INVALID`; audit |
| FR-SET-002 Sáng/tối | L | Sáng/tối/theo HĐH, lưu trong trình duyệt; biểu đồ đổi bảng màu | Tải lại giữ lựa chọn; tương phản đạt NFR-USB-002; xác minh Demo |

## 6. Máy trạng thái (SRS 3.16)

Chuyển không có trong bảng bị từ chối, không ghi dữ liệu; yêu cầu tới đúng trạng thái hiện tại là idempotent.

### 6.1 Alert

| Từ | Sự kiện | Đến | Tác nhân / điều kiện |
|---|---|---|---|
| (mới) | Sự kiện bất thường đầu tiên | NEW | Hệ thống (FR-ING-005) |
| NEW | Xác nhận | ACKNOWLEDGED | ANALYST, ADMIN |
| NEW, ACKNOWLEDGED | Đóng | RESOLVED | ANALYST, ADMIN; ghi chú khuyến nghị |
| NEW, ACKNOWLEDGED | Đánh dấu báo động giả | FALSE_POSITIVE | ANALYST, ADMIN; **ghi chú bắt buộc** |
| NEW, ACKNOWLEDGED | Bất thường mới cùng host trong khoảng gom | (giữ nguyên) | Hệ thống cập nhật last_ts, event_count, max_score |
| RESOLVED, FALSE_POSITIVE | Mọi yêu cầu chuyển | (từ chối) | `ALERT_INVALID_STATE`; sự kiện mới cùng host tạo cảnh báo mới |

### 6.2 UploadJob

| Từ | Sự kiện | Đến | Điều kiện |
|---|---|---|---|
| (mới) | Tải tệp thành công | VALIDATING | FR-UPL-001 |
| VALIDATING | Hợp lệ (lỗi dòng ≤ 20%) | QUEUED | ≥ 1 dòng hợp lệ |
| VALIDATING | Không hợp lệ (> 20% hoặc thiếu cột) | REJECTED | Lưu lý do + danh sách lỗi |
| QUEUED | Bộ xử lý lấy job | RUNNING | Tối đa 1 job chạy đồng thời |
| RUNNING | Hoàn tất mọi lô | COMPLETED | Mọi dòng hợp lệ có điểm hoặc UNSCORED |
| RUNNING | ML lỗi 3 lần liên tiếp | FAILED | Giữ dữ liệu đã chấm |
| COMPLETED, FAILED, REJECTED | Xóa / quá 7 ngày | (xóa dữ liệu) | Người tạo, ADMIN; RUNNING không xóa được (`JOB_INVALID_STATE`) |

### 6.3 ReplaySession

| Từ | Lệnh/sự kiện | Đến | Điều kiện |
|---|---|---|---|
| (mới) | Tạo phiên | READY | FR-RPL-001, FR-RPL-003 |
| READY, PAUSED | Play | PLAYING | – |
| PLAYING | Pause | PAUSED | Dừng trong ≤ 1 giây |
| PLAYING, PAUSED | Seek, đổi tốc độ, Inject | (giữ nguyên) | Inject chỉ với track W |
| PLAYING | Hết dữ liệu | FINISHED | – |
| READY, PLAYING, PAUSED | Stop | STOPPED | – |
| FINISHED, STOPPED | Mọi lệnh | (từ chối) | `REPLAY_INVALID_STATE`; tạo phiên mới để phát lại |

Phiên tự hủy 2 giờ sau khi dừng.

## 7. Ma trận quyền (Bảng 72) và CRUD

| Tài nguyên / thao tác | Khách | VIEWER | ANALYST | ADMIN | INGEST |
|---|---|---|---|---|---|
| Đăng nhập, `/actuator/health` | ✓ | ✓ | ✓ | ✓ | – |
| Xem Tổng quan, Cảnh báo, Host, So sánh, ATT&CK, Benchmark | – | ✓ | ✓ | ✓ | – |
| Đổi trạng thái cảnh báo; xuất CSV | – | – | ✓ | ✓ | – |
| Yêu cầu diễn giải LLM mới | – | – | ✓ | ✓ | – |
| Tạo/điều khiển phiên phát lại; chèn tấn công | – | – | ✓ | ✓ | – |
| Upload tệp; xem/xóa job của mình | – | – | ✓ | ✓ | – |
| Quản lý tài khoản; nạp artifact; cài đặt (PUT); xem audit | – | – | – | ✓ | – |
| `POST /api/v1/ingest` | – | – | – | – | ✓ |

Thiếu xác thực → 401 (`AUTH_TOKEN_EXPIRED` / `AUTH_INVALID_CREDENTIALS`); thiếu quyền → 403 `ACCESS_DENIED` + audit. ML Service không công bố cổng ra máy chủ.

CRUD và lưu giữ (3.15, 4.5): User không xóa cứng, chỉ khóa. Event/Prediction/MetricResult/Curve/ModelRegistry từ artifact là bất biến (không sửa; xóa khi ADMIN gỡ artifact không hoạt động). Điểm mới tạo bản ghi Prediction mới. Alert: hệ thống tạo; ANALYST/ADMIN sửa trạng thái + ghi chú; không xóa (lịch sử). Explanation: phiên bản prompt mới tạo bản ghi mới. Setting: khởi tạo mặc định, ADMIN sửa. AuditLog: không sửa, giữ **30 ngày**. Sự kiện LIVE giữ **7 ngày**; upload **7 ngày** hoặc tới khi xóa; ReplaySession tự hủy **2 giờ** sau khi dừng; log vận hành **7 ngày**. Khóa API và mật khẩu không bao giờ lưu trong DB, log, tệp xuất.

## 8. Mã lỗi (SRS 3.18)

| Mã | HTTP | Điều kiện | Phục hồi | FR |
|---|---|---|---|---|
| AUTH_INVALID_CREDENTIALS | 401 | Sai tên/mật khẩu hoặc token không hợp lệ | Thông báo chung | AUT-001 |
| AUTH_LOCKED | 423 | Sai 5 lần/10 phút | Khóa 5 phút; ADMIN mở được | AUT-001 |
| AUTH_TOKEN_EXPIRED | 401 | Access hết hạn / refresh bị thu hồi | Về trang đăng nhập | AUT-002 |
| ACCESS_DENIED | 403 | Thiếu quyền / thao tác bị cấm | Từ chối, audit, không đổi dữ liệu | AUT-003/004 |
| NOT_FOUND | 404 | ID không tồn tại | Không trả dữ liệu | ALT-002, HST-002 |
| INPUT_INVALID | 400/413 | Tham số, bộ lọc, lô, cài đặt sai | Trả danh sách trường lỗi; giữ dữ liệu cũ | ING-002, ALT-001, SET-001 |
| CONFIG_INVALID | – | Cấu hình pipeline/env sai | Dừng bước, in hướng dẫn | DAT-005, MDL-001 |
| DATA_SOURCE_MISSING | – | Thiếu tệp / checksum lệch | Tải lại theo MAN-DATA; không ghi đè | DAT-001..003 |
| DATA_SCHEMA_MISMATCH | – | Thiếu cột/kiểu sai | Dừng, in cột thiếu | DAT-001..004 |
| SPLIT_INFEASIBLE | – | Không chia được | Chờ MAN-REV-006 | DAT-007 |
| INJECTION_TECHNIQUE_SEEN | – | Technique cấy đã có trong train/val | Loại khỏi T3, cập nhật TBD-03 | DAT-009 |
| FEATURE_FORBIDDEN | – | Đặc trưng chứa trường cấm | Dừng, sửa cấu hình | MDL-001 |
| ARTIFACT_INCOMPLETE | – | Artifact thiếu tệp | Không đóng gói; chạy lại bước thiếu | MDL-009 |
| IMPORT_DUPLICATE | 409 | SHA-256 đã nạp | Không nạp lại; có thể kích hoạt lại bản cũ | ING-001 |
| IMPORT_VERSION_MISMATCH | 422 | Hợp đồng ≠ 1.0 | Xuất lại artifact | ING-001 |
| MODEL_NOT_AVAILABLE | 422 | Track không có mô hình | Chọn track khác / nạp artifact | ING-003 |
| ML_SERVICE_UNAVAILABLE | 503 | ML lỗi hoặc > 200 ms/lô | Dùng điểm tính sẵn | ING-004, UPL-002 |
| LLM_UNAVAILABLE | 503 | LLM lỗi hoặc > 20 giây | Hiện SHAP, cho thử lại thủ công | XAI-003 |
| LLM_QUOTA_EXCEEDED | 429 | Vượt hạn mức nhà cung cấp hoặc 10 lần/phút/người | Tôn trọng Retry-After; dùng cache | XAI-003 |
| LLM_OUTPUT_INVALID | 502 | Đầu ra sai JSON schema | Không lưu; thử lại 1 lần | XAI-003 |
| REPLAY_INVALID_STATE | 409 | Lệnh sai trạng thái / vượt số phiên | Giữ nguyên phiên | RPL-001 |
| REPLAY_INJECT_UNSUPPORTED | 422 | Chèn vào phiên track L | Dùng phiên T1/T3 | RPL-002 |
| REPLAY_SOURCE_FORBIDDEN | 403 | Phát lại split khác test | Từ chối | RPL-003 |
| ALERT_INVALID_STATE | 409 | Chuyển trạng thái bị cấm | Giữ nguyên | ALT-003 |
| EXPORT_TOO_LARGE | 413 | Xuất > 100.000 dòng | Thu hẹp bộ lọc | ALT-004 |
| UPLOAD_TOO_LARGE | 413 | > 50 MiB hoặc > 200.000 dòng | Chia nhỏ tệp | UPL-001 |
| UPLOAD_SCHEMA_INVALID | 422 | Thiếu cột bắt buộc / sai mã hóa | Sửa theo §9.3 | UPL-001 |
| JOB_INVALID_STATE | 409 | Thao tác sai trạng thái job | Chờ job kết thúc | UPL-003 |

N/A (kèm lý do như `NO_POSITIVE_IN_TRAIN`), `TIMEOUT`, `UNSCORED` là **trạng thái dữ liệu**, không phải lỗi API.

Định dạng lỗi chung (RFC 9457 Problem Details):

```json
{ "code": "INPUT_INVALID", "status": 400, "message": "Tham số không hợp lệ",
  "details": [ { "field": "events[3].ts", "reason": "missing" } ], "traceId": "8f2c1e0a..." }
```

**Quy tắc trường đầu vào dùng chung (Bảng 7)**: AUT (tên 3–32 `[a-z0-9._-]`, mật khẩu 10–128 có chữ và số, JWT HS256 60 phút, refresh 24 giờ, token ingest 32–64 ký tự); DAT (tệp đúng `data/raw/<source>/`, SHA-256 khớp `data/raw/CHECKSUMS.txt`, YAML hợp lệ theo `configs/schema/*.json`); MDL (seed ∈ {13, 42, 2026}, siêu tham số theo Bảng 23 hoặc ghi lệch trong manifest); XAI (prompt có `prompt_version`, input ≤ 4.000 token, output khớp JSON schema, summary ≤ 120 từ, temperature 0,2); ING (lô 1–500, ≤ 2 MiB, ts ≤ 24 giờ tương lai, artifact hợp đồng 1.0); RPL (scenario ∈ {T1,T2,T3}, speed ∈ {1,10,50,100}, seekPercent 0–100); FLT (from < to, khoảng ≤ 90 ngày, size ∈ {20,50,100}, sort theo cột cho phép, tìm kiếm ≤ 200 ký tự); ALT (ghi chú ≤ 500, hàng loạt ≤ 100); UPL (UTF-8, phẩy, ≤ 50 MiB, ≤ 200.000 dòng); SET (0 < b1 < b2 < b3 < 1; khoảng gom 10–600 giây).

## 9. Dữ liệu và hợp đồng (SRS Chương 4)

### 9.1 DR-01 `endpoint_event` (Mục 4.6)

| Trường | Ý nghĩa | BETH | LMD-2023 (Sysmon) | EVTX mẫu | Đặc trưng? |
|---|---|---|---|---|---|
| event_uid | Định danh xác định | sinh | sinh | sinh | Không |
| ts | Thời điểm UTC | timestamp (giây tương đối) + mốc ghi trong datasheet | UtcTime, SystemTime | TimeCreated | Chỉ dẫn xuất (giờ, khoảng cách) |
| host_id | Máy (đã ẩn danh `h_xxxxxxxx`) | hostName | Computer | host test được chọn | Không |
| os_family | windows / linux | linux | windows | windows | Không (chọn track) |
| log_channel | sysmon / security / ebpf | ebpf | sysmon | sysmon | Không |
| event_category | process, network, file, registry, dns, auth, system | suy từ eventName | suy từ EventID (Bảng 77) | như LMD | Có |
| event_code | Log key gốc | eventName | EventID | EventID | Có |
| user | Người dùng (`u_xxxxxxxx`) | userId | User | user test được chọn | Chỉ dẫn xuất (đặc quyền) |
| process_name | Tiến trình | processName | basename Image | như LMD | Có (tần suất, top-200) |
| parent_process_name | Tiến trình cha | tra theo parentProcessId (nếu có) | basename ParentImage | như LMD | Có (độ hiếm cặp) |
| command_line | Tham số | args | CommandLine | như LMD | Có (TF-IDF, độ dài, entropy) |
| target | Đích | args (tệp/địa chỉ) | TargetFilename, DestinationIp:Port, TargetImage, QueryName | như LMD | Có (cổng, đường dẫn hệ thống) |
| outcome | Kết quả | dấu của returnValue | – | – | Có |
| num_args | Số tham số | argsNum | số token CommandLine | như LMD | Có |
| raw_message | Bản gốc rút gọn | dòng CSV | JSON các trường | XML/JSON | Cấm |
| label | Nhãn số | evil | lớp ≠ Normal → 1 | 1 | Cấm |
| label_class | Nhãn chi tiết | sus/evil | Normal/EoRS/EoHT | technique | Cấm |
| label_source | Nguồn nhãn | original | original | injected | Cấm |
| attack_technique, attack_tactic | ATT&CK | – | ánh xạ (FR-XAI-002) | bảng ánh xạ | Cấm |
| source_dataset, split, scenario | Metadata | beth | lmd2023 | evtx_attack | Cấm |

Trường bắt buộc sau ánh xạ: `ts`, `host_id`, `os_family`, `log_channel`, `event_code`. Ngoài các trường Cấm, tuyệt đối không làm đặc trưng: `EventRecordID`, `ProcessId`, `ProcessGuid`, `ParentProcessId`, `ParentProcessGuid`, `ThreadID`, `LogonId`, `LogonGuid`, `processId`, `threadId`, `stackAddresses`, `event_uid`, `host_id` (BR-03). Riêng BETH được dùng cờ dẫn xuất: `processId ∈ {0,1,2}`, `parentProcessId ∈ {0,1,2}`, `userId < 1000`, `mountNamespace = 4026531840`.

`event_uid` = SHA-256 hex (64 ký tự) của `source_dataset|source_file|row_or_record_id`. Thời gian `timestamptz` UTC; điểm `double precision`.

Bảng 77 – Event ID Sysmon → event_category: 1 Process Create → process; 2 File creation time changed → file; 3 Network connection → network; 4 Sysmon service state → system; 5 Process terminated → process; 7 Image loaded → process; 10 Process access → process; 11 File create → file; 12, 13 Registry → registry; 16 Sysmon config change → system; 17, 18 Pipe → process; 22 DNS query → dns; 23 File delete → file; 255 Error → system.

### 9.2 Từ điển trường cốt lõi khác (Mục 4.2)

`Event.label` 0/1 hoặc null (null với LIVE/UPLOAD, không bao giờ là đặc trưng); `Event.label_source` ∈ original, injected, injected_live; `Event.split` ∈ train, val, test (null với LIVE/UPLOAD); `Event.scenario` ∈ T1, T2, T3, LIVE, UPLOAD-<jobId>; `Event.score_status` ∈ SCORED, PENDING, UNSCORED; `Prediction.score_norm` [0,1]; `Prediction.score_source` ∈ ONLINE, PRECOMPUTED; `ModelRegistry.tau` [0,1]; `Alert.severity` ∈ LOW, MEDIUM, HIGH, CRITICAL; `Alert.status` theo §6.1; `Explanation.shap_top5` mảng 5 `{feature, label_vi, value, contribution}`; `Explanation.llm_text` `{summary, reasons, suggested_actions, cited_features}`; `Explanation.faithfulness` [0,1]; `AttackCandidate.confidence` ∈ HIGH, MEDIUM, LOW; `User.password_hash` BCrypt cost ≥ 10; `ArtifactImport.sha256` duy nhất.

Mô hình logic (Hình 5): User(id, username, password_hash, role, enabled) 1–n ReplaySession, UploadJob, AuditLog; ArtifactImport(id, run_id, sha256, contract_version, active, status) 1–n ModelRegistry, MetricResult, Event(T1–T3); ModelRegistry(model_id, track W/L, family classic/sequence/ensemble, tau, threshold_policy P1/P2) 1–n Prediction, MetricResult, Curve; Event 1–n Prediction, 0..3 AttackCandidate, thuộc 0..1 Alert; Alert(id, host_id, scenario, first_ts, last_ts, event_count, max_score, severity, status) gồm 1..n Event, 0..n Explanation; Explanation(alert_id/event_uid, shap_top5 JSONB, llm_text JSONB, prompt_version, llm_model, faithfulness); AttackTechnique(technique_id, name, tactic) 1–n AttackCandidate(event_uid, technique_id, confidence, source); Prediction(event_uid, model_id, score_raw, score_norm, is_anomaly, score_source); MetricResult(scenario, variant, model, metric, mean, std, n_seeds, status OK/N_A); Curve(scenario, model_id, type ROC/PR/CONF_GRID, points JSONB); ReplaySession(id, owner, scenario, speed, scoring_mode, state, cursor); UploadJob(id, owner, file_name, rows, state, progress); AuditLog(actor, action, target, before/after, ts). Lược đồ vật lý bằng Flyway, giữ đúng tên trường.

Kiểm tra dữ liệu ba cấp: tệp/lô (định dạng, mã hóa, kích thước, cột, checksum) → bản ghi (kiểu, miền, bắt buộc, thời gian) → tập dữ liệu (split không giao, event_uid không trùng, tỷ lệ dương, rò rỉ). Lỗi ghi vị trí + loại + hướng sửa; bản ghi lỗi không làm hỏng bản ghi khác trừ khi vượt ngưỡng. Mọi điểm/metric/cảnh báo truy vết được về run_id, phiên bản mô hình, seed, hash dữ liệu; mọi ghi nhiều bảng trong giao dịch.

### 9.3 DR-02 CSV upload (Mục 4.7)

UTF-8 (BOM hoặc không), phẩy, dòng đầu là tên trường `endpoint_event`. **Bắt buộc**: `ts` (ISO 8601 có múi giờ hoặc epoch ms), `host_id`, `os_family`, `log_channel`, `event_code`. **Khuyến nghị**: `event_category`, `user`, `process_name`, `parent_process_name`, `command_line`, `target`, `num_args`. `label` chỉ để đối chiếu, không dùng chấm điểm. Cột lạ bỏ qua và liệt kê trong báo cáo. `event_uid` sinh lại phía server.

### 9.4 DR-03 Artifact (Mục 4.8)

`artifacts/<run_id>/`, `run_id` = `yyyyMMdd-HHmm-<gitShort>`, hợp đồng **1.0**, bảng Parquet zstd, tệp nhỏ JSON/CSV UTF-8, kiểm bằng `tools/validate_artifact.py`.

| Tệp | Nội dung |
|---|---|
| `manifest.json` | run_id, contract_version, created_at, git_commit, data_sha256{}, seeds[], libs{}, features[], policies{} |
| `model_registry.json` | [{model_id, track, family, tau, policy, weights?, files[]}] |
| `models/<track>/` | feature_pipeline.joblib, iforest.joblib, pca.joblib, rf.joblib, xgb.joblib, deeplog.pt, lstm_sup.pt, key_vocab.json, ecdf.json, ensemble.json |
| `events/<scenario>.parquet` | Sự kiện test theo `endpoint_event` |
| `predictions/<scenario>.parquet` | event_uid, model_id, seed, score_raw, score_norm, is_anomaly |
| `metrics.json` | per (scenario, variant, model, seed) + `aggregate` + `per_technique` (T3) |
| `curves/<scenario>_<model>_{roc,pr}.csv`, `confusion_grid.csv` | Đường cong, lưới 101 ngưỡng |
| `ablation.json`, `shap_topk.parquet`, `attack_candidates.parquet` | Ablation, SHAP, ATT&CK |
| `llm_explanations.jsonl` | Top-50/kịch bản, kèm prompt_version, faithfulness |
| `bench_stats.json`, `leakage_report.json`, `split_report.json`, `datasheet.md` | Benchmark |
| `attack_library.json` | Chuỗi sự kiện cấy dùng cho FR-RPL-002 |

### 9.5 Báo cáo và xuất (Mục 4.9–4.10)

CSV cảnh báo cột: `alert_id, scenario, host_id, first_ts, last_ts, event_count, max_score, severity, status, techniques, score_source, note`. Bảng so sánh mô hình (mean ± std, T1/T2/T3, full/dedup) từ `metrics.json`; hình ROC/PR sinh bằng `tools/make_figures.py` từ `curves/`; bảng ablation; heatmap T3; datasheet.

AuditLog ghi: đăng nhập thành công/thất bại, khóa tài khoản, quản lý tài khoản, nạp artifact, đổi cài đặt, đổi trạng thái cảnh báo, từ chối quyền (403), tạo/xóa job upload, tạo phiên phát lại, lệnh chèn tấn công. Mỗi bản ghi: thời điểm, người, hành động, đối tượng, giá trị trước/sau, IP, traceId. Mỗi bảng/hình trong báo cáo ghi run_id sinh ra nó.

## 10. Giao diện ngoài (SRS Chương 5)

- SPA tiếng Việt; điều hướng trái; thanh trên: bộ chọn kịch bản, khoảng thời gian, trạng thái kết nối, tài khoản. Mặc định tối kiểu SOC. Mức độ: Critical đỏ, High cam, Medium vàng, Low xanh dương (màu + chữ). Mọi trang có tải/rỗng/lỗi; N/A có chú thích; thời gian UTC+07:00 có tooltip UTC.
- 11 trang và REST/STOMP chi tiết: xem `FRONTEND_BACKEND_MAPPING.md`.
- REST: tiền tố `/api/v1`, JSON UTF-8, ISO 8601 UTC, phân trang `?page=0&size=20&sort=ts,desc`, OpenAPI 3 tại `/v3/api-docs`.
- Triển khai (Hình 6): container `web` (nginx + React build, proxy `/api`, `/ws`), `api` (Spring Boot), `ml` (FastAPI, nội bộ), `db` (PostgreSQL 16); volume `/artifacts` chỉ đọc cho ml; api gọi ml HTTP JSON timeout **200 ms** (`/predict`) và **25 giây** (`/explain`). Cổng ghi trong sơ đồ: 8080/8081 (kiểm lại khi viết `docker-compose.yml`); `ML_SERVICE_URL=http://ml:8000`.
- WebSocket xác thực bằng access token trong khung CONNECT. Dữ liệu gửi LLM chỉ trường đã ẩn danh, không nhãn thật; 429 → tôn trọng Retry-After.

## 11. Yêu cầu phi chức năng (SRS Chương 6)

| ID | Yêu cầu | Ngưỡng / xác minh |
|---|---|---|
| NFR-PERF-001 | API dashboard | ≤ 3 triệu sự kiện, 5 người đồng thời: p95 ≤ 1,5 giây cho `/overview`, `/timeline`, `/alerts` (50 dòng), `/metrics`; load test k6/JMeter |
| NFR-PERF-002 | Chấm điểm trực tuyến | Lô 50 sự kiện p95 ≤ 200 ms; `tools/bench_predict.py` |
| NFR-PERF-003 | Phát lại | 100×: ≥ 100 sự kiện/giây trong 10 phút, không mất sự kiện, UI ≥ 30 fps |
| NFR-PERF-004 | Upload | 200.000 dòng ≤ 5 phút |
| NFR-SEC-001 | Xác thực | BCrypt cost ≥ 10; khóa JWT ≥ 256 bit từ env; access 60 phút, refresh 24 giờ; kiểm vai trò mọi endpoint; test quyền Bảng 72 đạt 100% |
| NFR-SEC-002 | Bí mật | LLM key, mật khẩu DB, JWT key, ANON_KEY, INGEST_TOKEN chỉ trong `.env` (gitignored); không trong bundle, log, tệp xuất, artifact, ảnh chụp; gitleaks sạch; tìm khóa trong `dist/` = 0 |
| NFR-SEC-003 | Đầu vào | Kiểm kích thước/kiểu/miền theo Bảng 7; truy vấn tham số hóa; thoát CSV injection; không render HTML từ log; đầu vào xấu không gây thực thi hay 500 |
| NFR-REL-001 | Suy giảm có kiểm soát | ML/LLM chết: mọi trang vẫn chạy với dữ liệu tính sẵn, phát lại tiếp tục PRECOMPUTED, có biểu tượng trạng thái; bật lại tự phục hồi ≤ 30 giây (fault injection) |
| NFR-REL-002 | Idempotent | Nạp artifact (sha256), ingest (event_uid), chuyển trạng thái (trạng thái đích) |
| NFR-AVL-001 | Khởi động một lệnh | `docker compose up -d` trên máy sạch; healthcheck db, ml, api, web; sẵn sàng ≤ 10 phút (gồm build) / ≤ 2 phút (có image); MAN-SYS-004 |
| NFR-USB-001 | Dễ dùng | Tổng quan → chi tiết Critical ≤ 3 bấm; 3/3 người thử ≤ 60 giây (MAN-SYS-002) |
| NFR-USB-002 | Tiếp cận | Tương phản ≥ 4,5:1 (WCAG 2.1 AA) cả hai chế độ; mức độ không chỉ bằng màu; dùng được bằng bàn phím |
| NFR-MNT-001 | Mở rộng mô hình | Thêm mô hình chỉ cần tệp + mục `model_registry.json`; FE đọc danh sách từ API (thử với `lof` giả) |
| NFR-MNT-002 | Chất lượng mã | Cấu trúc `pipeline/`, `ml-service/`, `api/`, `web/`, `docs/`; linter ruff, Checkstyle/Spotless, ESLint; unit test metric, ECDF, mức độ, máy trạng thái; `make check` xanh trước G4 |
| NFR-PRT-001 | Khả chuyển | Linux, Windows (WSL2), macOS có Docker; image linux/amd64, ghi chú arm64; chạy trên ≥ 2 HĐH |
| NFR-CMP-001 | Trình duyệt | Chrome, Edge, Firefox (2 bản gần nhất), ≥ 1366×768 (MAN-SYS-003) |
| NFR-REP-001 | Tái lập | `make reproduce` sinh lại mọi bảng/hình; manifest ghi commit, SHA-256 dữ liệu, phiên bản thư viện, cấu hình, seed; mô hình cổ điển trùng 4 chữ số, học sâu lệch ≤ 0,01 F1 |
| NFR-REP-002 | Toàn vẹn đánh giá | 4/4 kiểm thử: không trường cấm; calibrate không đọc test; split không giao; cấy chỉ ở test |
| NFR-DAT-001 | Giấy phép | Kho và tệp nộp không chứa dữ liệu thô; datasheet ghi giấy phép + trích dẫn |
| NFR-DAT-002 | Nhất quán số liệu | Dashboard = `metrics.json` (4 chữ số); `tools/check_dashboard_consistency.py` khớp 100% trang So sánh |
| NFR-OBS-001 | Nhật ký | Log JSON (thời điểm, mức, traceId, endpoint, độ trễ, mã kết quả), không bí mật/prompt đầy đủ; `/actuator/health`, `/health`; truy vết ingest qua API và ML bằng traceId |

## 12. Quy tắc nghiệp vụ (Phụ lục G)

| ID | Quy tắc |
|---|---|
| BR-01 | Chỉ dùng dữ liệu công khai; không tự thu/sinh log thô |
| BR-02 | Không phát hành lại dữ liệu thô; chỉ script, chỉ số tổng hợp, datasheet; định danh được ẩn danh |
| BR-03 | Nhãn, metadata nguồn, định danh kỹ thuật không bao giờ là đặc trưng |
| BR-04 | Ngưỡng và trọng số ensemble chỉ chọn trên validation; T3 dùng lại ngưỡng T1 |
| BR-05 | Chia theo host (BETH) hoặc thời gian/khối thời gian (LMD); không chia ngẫu nhiên theo sự kiện |
| BR-06 | Sự kiện cấy chỉ ở test; technique cấy không có trong train/val; luôn `label_source=injected` |
| BR-07 | Phát lại chỉ dữ liệu test của artifact hoạt động |
| BR-08 | Số liệu dashboard và báo cáo từ artifact đóng băng có phiên bản; không sửa tay |
| BR-09 | LLM chỉ diễn giải, không quyết định nhãn; luôn hiển thị cùng SHAP và huy hiệu bám sát |
| BR-10 | Ba vai trò, quyền theo Bảng 72, không tự đăng ký |
| BR-11 | Mỗi cảnh báo đúng một trạng thái theo máy trạng thái; mức độ gán khi tạo, không đổi khi cài đặt đổi |
| BR-12 | Mỗi technique gán cho sự kiện phải có nguồn (cấy, nhãn gốc, luật đã duyệt) và mức tin cậy |
| BR-13 | Bí mật chỉ phía server; không ra trình duyệt, log, tệp |
| BR-14 | Metric/giá trị không tính được hiển thị N/A kèm lý do; không thay bằng 0 |

## 13. Định nghĩa metric và giao thức (Phụ lục D)

Mỗi metric lưu giá trị, trạng thái OK/N/A, tử số, mẫu số, run_id, seed, biến thể. 0 chỉ khi mẫu số hợp lệ và tử số 0. Không so sánh trực tiếp metric giữa kịch bản khác dữ liệu.

| Metric | Công thức | N/A khi |
|---|---|---|
| Precision | TP/(TP+FP) | TP+FP = 0 |
| Recall | TP/(TP+FN) | không có dương |
| F1 | 2PR/(P+R) | P hoặc R là N/A |
| FPR / Specificity | FP/(FP+TN); 1 − FPR | không có âm |
| AUC-ROC | `roc_auc_score` | chỉ một lớp |
| AUC-PR | `average_precision_score` | không có dương |
| Precision@100 | dương trong top-100 / 100 | test < 100 sự kiện |
| Recall theo technique | TPt/(TPt+FNt) với `attack_technique=t` | chỉ T3 |
| Thời gian train/suy luận | giây thực; suy luận 1.000 mẫu, trung vị 5 lần; ghi cấu hình máy | – |
| AUC adversarial | AUC trung bình 5-fold cấy/nền | PASS ≤ 0,75 < WARN ≤ 0,90 < FAIL |
| Faithfulness | \|cited ∩ top-5\| / \|cited\| | 0 khi cited rỗng |
| Tỷ lệ trùng | số test `dup_in_train` / số test | – |

Giao thức: cùng benchmark, split, biến đổi đặc trưng, chính sách ngưỡng, công cụ metric; báo cáo từng kịch bản trước khi tổng hợp; mọi khẳng định "tốt hơn" kèm mean ± std 3 seed; chênh lệch nhỏ hơn tổng độ lệch chuẩn → "tương đương"; không suy rộng sang môi trường doanh nghiệp. So sánh tham khảo (MAN-EXP-003): BETH AUC tốt nhất công bố 0,850 (Isolation Forest); LMD-2023 Extra Trees F1 99,41% trên thiết lập khác. Kết quả "quá đẹp" (F1 ≥ 0,99 hoặc AUC-ROC ≥ 0,999) phải điều tra rò rỉ.

## 14. Use case (Phụ lục C)

| UC | Tên | Tác nhân | FR |
|---|---|---|---|
| UC-01 | Đăng nhập và đăng xuất | ADMIN, ANALYST, VIEWER | AUT-001..003 |
| UC-02 | Quản lý tài khoản và cài đặt | ADMIN | AUT-004, SET-001 |
| UC-03 | Xây dựng benchmark | RESEARCHER | DAT-001..011 |
| UC-04 | Huấn luyện và đánh giá mô hình | RESEARCHER | MDL-001..009, XAI-001..004 |
| UC-05 | Nạp artifact vào hệ thống | ADMIN | ING-001, MDL-009 |
| UC-06 | Theo dõi tổng quan | ANALYST, VIEWER | OVR-001..003, HST-001, ING-006 |
| UC-07 | Điều tra và phân loại cảnh báo | ANALYST | ALT-001..003, XAI-001..004, HST-002 |
| UC-08 | Phát lại và chèn tấn công | ANALYST | RPL-001..003, ING-003..006 |
| UC-09 | Gửi log trực tiếp | Log Sender | ING-002..006 |
| UC-10 | So sánh mô hình | ANALYST, VIEWER | CMP-001..003 |
| UC-11 | Xem heatmap ATT&CK | ANALYST, VIEWER | ATK-001..002, XAI-002 |
| UC-12 | Upload và phân tích tệp | ANALYST | UPL-001..003 |
| UC-13 | Xuất cảnh báo CSV | ANALYST | ALT-004 |
| UC-14 | Khám phá benchmark | ANALYST, VIEWER | BEN-001..002, DAT-010..011 |

Luồng chính đáng nhớ: UC-05 kiểm hợp đồng → nạp trong giao dịch → đặt active → báo ML Service tải lại mô hình. UC-07 mở cảnh báo → SHAP → "Diễn giải" (cache hoặc `/explain`) → đổi trạng thái + audit. UC-09 ingest → lưu → `/predict` (200 ms) → mức độ, gom → `/topic/alerts` → 202.

## 15. Quyết định chờ chốt (Phụ lục F)

Không chạy thực nghiệm chính thức với cấu hình phụ thuộc TBD chưa chốt. Trạng thái thực tế ghi ở `PRODUCT_STATUS.md`.

| ID | Quyết định | Tác động | Hạn | Bước MAN |
|---|---|---|---|---|
| TBD-01 | Dùng LMD-2023 hay chuyển ATLASv2 (single-host) | FR-DAT-002 | 18:00 25/11/2026 | MAN-DATA-002, 003 |
| TBD-02 | Nhà cung cấp + mô hình LLM, hạn mức thực tế (mặc định Gemini bậc miễn phí; dự phòng Groq/OpenRouter) | FR-XAI-003 | 12:00 26/11/2026 | MAN-ACC-003 |
| TBD-03 | 4–6 technique T3 (đề xuất T1003.001, T1059.001, T1053.005, T1218.011, T1047; loại trùng LMD: T1210, T1550.002, T1550.003) | FR-DAT-003, 009, FR-ATK-002 | 22:00 26/11/2026 | MAN-REV-003 |
| TBD-04 | Thông tin trang bìa | Bìa, chân trang | Trước nộp | MAN-DOC-001 |
| TBD-05 | Mốc mức độ cuối (mặc định 0,25/0,5/0,75; mục tiêu Critical ~5–15% cảnh báo) | FR-ING-005, FR-SET-001 | 22:00 28/11/2026 | MAN-EXP-005 |
| TBD-06 | Dùng nhãn `sus` của BETH làm nhãn yếu cho mô hình có giám sát T2 hay giữ N/A | FR-MDL-002, 003 | Sau Demo 1 | MAN-ADV-002 |
| TBD-07 | Định hướng giảng viên (Linux hay Windows, mức đầu tư LLM, định dạng báo cáo) | Toàn bộ | Sau Demo 1 | MAN-ADV-002, 003 |

## 16. Nghiệm thu và quản lý thay đổi (Phụ lục I)

Nghiệm thu khi: (1) 100% FR High; (2) ≥ 80% FR Medium (≥ 16/20); (3) toàn bộ NFR-SEC, NFR-REP-002, NFR-DAT-001, NFR-DAT-002, NFR-REL-001, NFR-AVL-001 đạt; (4) mọi TBD chốt hoặc ghi rõ ảnh hưởng; (5) cổng G0–G5 đã qua. Bằng chứng: mã kiểm thử/kịch bản demo, cấu hình, dữ liệu vào, kết quả quan sát, Pass/Fail/Blocked, người và ngày; phiên bản Docker, Java, Python, Node, trình duyệt, run_id active, LLM, `.env` (không ghi giá trị).

Quản lý thay đổi sau baseline 24/11/2026 (I.3): (1) ghi nhận (mã bị ảnh hưởng, nguyên nhân, người đề xuất); (2) phân tích tác động qua ma trận truy vết; (3) trưởng nhóm phê duyệt (và giảng viên nếu đổi phạm vi), kết quả đóng băng không bị ghi đè – thay đổi thực nghiệm tạo run_id mới; (4) cập nhật tài liệu + một dòng Lịch sử phiên bản. Mã yêu cầu giữ ổn định; yêu cầu bị loại đánh dấu "Đã hủy", không tái sử dụng mã.

## 17. Planning – lịch, cổng, vai trò, bước thủ công

**Lịch**: D1–D7 = 25/11–01/12/2026 (giờ Việt Nam). Họp 9:00 và 21:00. Việc trễ quá nửa ngày → phương án dự phòng.

| Ngày | Việc kỹ thuật chính |
|---|---|
| D1 (T4 25/11) | ETL BETH; môi trường Python, IForest/RF trên BETH; khung Spring Boot, Flyway, Docker Compose; khung React, layout, mock |
| D2 (T5 26/11) | ETL LMD, split, dedup; 4 mô hình cổ điển cả hai track, artifact v0; import job, `/overview`, `/alerts`; trang Tổng quan, Cảnh báo với API thật |
| D3 (T6 27/11) | Cấy T3, adversarial validation; DeepLog, LSTM (Colab), 3 seed; `/models`, `/metrics`, `/curves`, `/events`, `/hosts`; trang So sánh, ngăn chi tiết |
| D4 (T7 28/11) | Datasheet; ensemble, ablation, SHAP, ATT&CK; ML Service `/predict` `/explain`, ingest, dự phòng; ATT&CK heatmap, Host, Benchmark |
| D5 (CN 29/11) | LLM top-50, đóng băng; phát lại, chèn tấn công, upload, JWT; trang Phát lại, Upload, Đăng nhập, panel giải thích |
| D6 (T2 30/11) | Tích hợp, sửa lỗi, làm đẹp; viết báo cáo |
| D7 (T3 01/12) | Slide, README, tổng duyệt, nộp |

**Cổng chất lượng**:

| Cổng | Thời điểm | Tiêu chí |
|---|---|---|
| G0 | D1 12:00 | Kho riêng tư + bảo vệ nhánh + `.gitignore` đúng; `.env` trên 4 máy, `docker compose config` không lỗi; `openapi.yaml` đã ký, mock server chạy |
| G1 | D1 18:00 | BETH, LMD-2023 (hoặc quyết định ATLASv2), EVTX có trên máy; TBD-01 bằng văn bản; `CHECKSUMS.txt`, `data_sources.md` |
| G2 | D2 22:00 | Benchmark v0 qua MAN-REV-001, 006; 4 mô hình cổ điển có kết quả T1/T2, artifact v0 nạp được; Tổng quan, Cảnh báo, chi tiết rút gọn chạy dữ liệu thật; lịch demo GV; cấu hình thực nghiệm chốt |
| G3 | D5 22:00 | Mọi FR High nhóm DAT, MDL, XAI, ING, RPL đạt; kết luận rò rỉ ký; ATT&CK duyệt; T3 chốt; kiểm tra hợp lý kết quả; LLM demo đã kiểm; tag `results-v1`; dashboard khớp `metrics.json` 100% |
| G4 | D6 22:00 | Mọi FR High; ≥ 80% FR Medium; UX, trình duyệt, máy sạch đạt; rà bí mật 0 phát hiện; video dự phòng |
| G5 | D7 | Bìa đầy đủ; báo cáo duyệt số liệu; tổng duyệt 2 lần; tệp nộp mở được |

**Vai trò**: TN trưởng nhóm (chốt TBD, giữ cổng, làm việc GV, đóng băng, nộp); TV1 dữ liệu (tải, ETL, schema, split, cấy, rò rỉ, datasheet); TV2 học máy (đặc trưng, 6 mô hình, ensemble, metric, SHAP, ATT&CK, LLM, ML Service); TV3 backend/DevOps (Spring Boot, PostgreSQL, WebSocket, phát lại, upload, Docker Compose, bảo mật); TV4 frontend/tài liệu (React 11 trang, ảnh chụp, video, slide). Nhóm 3 người: bỏ yêu cầu Low.

**Nguyên tắc tự động hóa vs thủ công**: mọi việc lặp lại, có quy tắc, kiểm chứng bằng máy → script (NFR-REP-001). Năm lý do bắt buộc có con người: L1 pháp lý/giấy phép; L2 danh tính và bí mật; L3 phán đoán chuyên môn và trách nhiệm học thuật; L4 tương tác người–người; L5 kiểm chứng cuối trên môi trường thật.

**41 bước thủ công** (tên tắt; chi tiết Planning Chương 4):

| Nhóm | Bước |
|---|---|
| ACC | 001 tạo kho + phân quyền + `.gitignore`; 002 Kaggle token; 003 khóa LLM + chốt TBD-02 (`docs/llm_quota.md`, nhu cầu 150 lời gọi + 100 dự phòng); 004 tạo/phân phối `.env`, ghi `docs/secrets_owner.md`; 005 cài Docker (WSL2 `memory=8GB`); 006 Colab GPU |
| DATA | 001 tải BETH; 002 LMD-2023 + chốt TBD-01; 003 ATLASv2 (có điều kiện); 004 clone EVTX-ATTACK-SAMPLES, `configs/evtx_inventory.csv`; 005 `data/raw/CHECKSUMS.txt` + `docs/data_sources.md`; 006 chia sẻ dữ liệu thô nội bộ |
| REV | 001 rà ánh xạ schema (20 bản ghi/nguồn, `docs/reviews/schema_review.md`); 002 duyệt ánh xạ ATT&CK (`reviewed_by`, `reviewed_at`, `configs/attack_catalog.json`); 003 chốt T3 (TBD-03, `configs/bench.yaml`); 004 kiểm nhãn ngẫu nhiên (`label_review.md`); 005 quyết định rò rỉ (`leakage_decision.md`); 006 duyệt split |
| EXP | 001 chốt cấu hình (`exp: freeze config v1`, ≤ 30 phút/seed); 002 giám sát huấn luyện chuỗi (≥ 2/3 seed); 003 kiểm tra hợp lý (`results_sanity.md`); 004 đọc kiểm LLM (`llm_review.md`, > 30% sai → sửa prompt); 005 chốt mốc mức độ (TBD-05); 006 đóng băng (`make reproduce`, tag `results-v1`, lỗi sau đóng băng → `results-v2`, không sửa đè); 007 chọn kịch bản demo (`docs/demo_script.md`) |
| SYS | 001 ký hợp đồng API/artifact (`docs/openapi.yaml`, `docs/contracts_signoff.md`, mock Prism); 002 UX 3 người (`ux_review.md`); 003 3 trình duyệt × 2 độ phân giải; 004 chạy máy sạch; 005 rà bí mật (gitleaks, `git ls-files`, `web/dist/`); 006 review chéo `split`, `calibrate`, `ensemble`, `evaluate`, `SecurityConfig`, `AlertStateMachine`, `ReplayService` |
| ADV | 001 đặt lịch demo GV; 002 trình bày + biên bản (TBD-06, 07); 003 cập nhật SRS theo góp ý; 004 xác nhận yêu cầu nộp (`docs/submission.md`) |
| DOC | 001 bìa (TBD-04); 002 báo cáo (số liệu từ `results-v1`, ghi run_id); 003 ảnh chụp 11 trang (`docs/screenshots/`); 004 video dự phòng; 005 tổng duyệt; 006 nộp bài |

**Rủi ro chính**: R1 không tải được LMD-2023; R2 hết hạn mức LLM khi demo (tạo sẵn top-50, cache, khóa dự phòng); R3 dữ liệu cấy bị nhận ra (lọc kênh Sysmon, căn thời gian, MAN-REV-005); R4 mô hình chuỗi không kịp (30 phút/seed, 1 seed, bỏ khỏi ensemble); R5 kết quả "quá đẹp"; R6 tích hợp FE–BE–ML trễ (hợp đồng ký D1, mock, FE đọc JSON tĩnh nếu cần); R7 lộ khóa/dữ liệu; R8 hệ thống lỗi khi demo (điểm tính sẵn, máy thứ hai, video); R9 GV đổi hướng; R10 thành viên vắng. Khi bước thủ công bị chặn: báo ngay, quá nửa ngày → phương án dự phòng, cập nhật Phụ lục F nếu đổi yêu cầu, ghi `docs/decisions.md`.
