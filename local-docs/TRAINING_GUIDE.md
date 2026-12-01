# Hướng dẫn huấn luyện và xuất artifact (`pipeline.models`)

Phạm vi: FR-MDL-001..009, FR-XAI-001..004 (phần ngoại tuyến). Đọc sau `local-docs/DATA_GUIDE.md`, tài liệu do pipeline-data viết, hướng dẫn tạo `data/processed/`.
Hợp đồng: đầu vào theo `docs/contracts/PROCESSED_DATA_CONTRACT.md`, đầu ra theo `docs/contracts/ARTIFACT_CONTRACT.md` (bản 1.0).

## 1. Chuẩn bị môi trường

```bash
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r pipeline/requirements-train.txt   # Windows
# Linux/macOS: .venv/bin/python -m pip install -r pipeline/requirements-train.txt
```

- `pipeline/requirements.txt` gồm các thư viện cần để **nạp và chấm điểm** artifact (ml-service cài tệp này). `scikit-learn==1.9.1` và `xgboost==3.4.1` được cố định phiên bản vì mô hình lưu bằng joblib/pickle: phiên bản lúc huấn luyện phải trùng phiên bản lúc chạy ml-service. Phiên bản thực tế được ghi vào `manifest.json → libs`.
- `pipeline/requirements-train.txt` thêm httpx (gọi LLM), matplotlib (vẽ hình), pytest và ruff.
- torch CPU được cài từ `https://download.pytorch.org/whl/cpu`. Nếu thiếu torch, deeplog và lstm_sup có `status=N/A`, `reason=TORCH_UNAVAILABLE`; các mô hình còn lại vẫn chạy bình thường.
- Mọi lệnh chạy **từ thư mục gốc repo**.

## 2. Chạy nhanh: artifact demo tổng hợp

```bash
.venv/Scripts/python.exe -m pipeline.demo --out artifacts
# Windows: scripts\ead.ps1 demo-artifact     Linux: make demo-artifact
```

Lệnh này lần lượt sinh dữ liệu tổng hợp (`pipeline.data synth`, seed 42) vào `data/processed-demo/`, huấn luyện theo `configs/exp.demo.yaml`, rồi xuất `artifacts/<yyyyMMdd-HHmm>-demo000/` kèm `.tar.gz` và `.sha256`. Manifest có `synthetic: true`, dashboard hiện nhãn "DỮ LIỆU DEMO TỔNG HỢP". Thời gian chạy khoảng 4–6 phút trên CPU 8–20 luồng. Nếu đã có sẵn dữ liệu, thêm `--skip-synth` để bỏ bước sinh dữ liệu.

## 3. Chạy trên dữ liệu thật

1. Làm theo DATA_GUIDE: `python -m pipeline.data build --config configs/bench.yaml`. Kết quả là `data/processed/track_W.parquet`, `track_L.parquet`, `injected_T3.parquet` và `bench/*`.
2. Huấn luyện, hiệu chỉnh, đánh giá và tính trước phần giải thích:
   ```bash
   .venv/Scripts/python.exe -m pipeline.models run --config configs/exp.yaml
   ```
   Kết quả ghi vào `data/work/<run_id>/`, có đúng cây thư mục của artifact. Lệnh ghi nguyên tử: nếu lỗi giữa chừng thì run cũ không bị ghi đè.
3. Xuất artifact:
   ```bash
   .venv/Scripts/python.exe -m pipeline.models export --config configs/exp.yaml --out artifacts/
   # chọn run cụ thể: --run-id 20261201-0930-a1b2c3d
   ```
   Lệnh sao chép run vào `artifacts/<run_id>/` và tạo `<run_id>.tar.gz` cùng `<run_id>.tar.gz.sha256` (FR-MDL-009). `run_id` có dạng `yyyyMMdd-HHmm-<git short>`; nếu không lấy được git thì phần cuối là `nogit00`.
4. Kiểm tra (bắt buộc trước khi nạp) – rồi in bảng so sánh: `python tools/model_report.py artifacts/<run_id>`:
   ```bash
   .venv/Scripts/python.exe tools/validate_artifact.py artifacts/<run_id> --load   # PASS/FAIL từng mục, exit 0/1
   .venv/Scripts/python.exe tools/verify_metrics.py artifacts/<run_id>             # tính lại metric + ensemble, sai số < 1e-6
   .venv/Scripts/python.exe tools/make_figures.py artifacts/<run_id> --out figures/ # ROC/PR PNG cho báo cáo (tùy chọn)
   ```
   Hai lệnh đầu gộp lại thành `make validate RUN=<run_id>` (hoặc `scripts\ead.ps1 validate <run_id>`).
5. Nạp vào dashboard bằng một lệnh: `python scripts/import_artifact.py artifacts/<run_id>` (hoặc `<run_id>.tar.gz`; kiểm sha256 → validate → nạp → kích hoạt qua API). Cách tay: chép thư mục `artifacts/<run_id>/` vào thư mục artifact mà docker compose mount (mặc định `./artifacts`), đăng nhập ADMIN, vào **Admin → Nạp artifact**, chọn `run_id` rồi kích hoạt. ml-service sẽ được `POST /reload` (xem `RUNBOOK.md` §2).

## 4. Các bước bên trong `run`

| Bước | Làm gì | Mã |
|---|---|---|
| Đặc trưng | Fit **chỉ trên train**: giờ trong ngày (sin/cos), one-hot `event_category` và 30 `event_code` phổ biến nhất, độ dài/entropy/ký tự đặc biệt của dòng lệnh, `num_args`, đặc điểm của đích (IP, cổng < 1024, thư mục hệ thống, tệp thực thi), `outcome` thất bại, độ hiếm của tiến trình/tiến trình cha/cặp cha→con/log key (−log tần suất train), TF-IDF n-gram ký tự 3–5 của `command_line` (500 chiều). Log key = (`event_code`, `process_name` nếu thuộc top-200, ngược lại `OTHER`). Nếu dùng trường cấm (BR-03) → `FEATURE_FORBIDDEN` | FR-MDL-001 |
| Cổ điển | iforest, pca, rf, xgb với siêu tham số theo SRS Bảng 23. rf/xgb trên T2 → N/A `NO_POSITIVE_IN_TRAIN` | FR-MDL-002 |
| Chuỗi | DeepLog (h=10, g=9, chỉ cửa sổ train có nhãn 0, dừng sớm theo loss next-key trên val) và lstm_sup (BiLSTM + attention, cửa sổ 50, dừng sớm theo AUC-PR val). Điểm theo kiểu nhân quả, xem §7 | FR-MDL-003 |
| Hiệu chỉnh | ECDF lấy 1001 phân vị điểm thô trên **validation** (làm tròn 9 chữ số); P1 (val ≥ 30 dương): τ cho F1 lớn nhất; P2: τ = phân vị 99% điểm âm của val. T3 dùng τ của T1 | FR-MDL-004 |
| Ensemble | Lưới w ∈ {0; 0,25; 0,5; 0,75; 1} (tổng bằng 1), chọn bộ cho AUC-PR val lớn nhất (P1); T2 dùng trọng số đều | FR-MDL-005 |
| Đánh giá | Mọi (kịch bản × mô hình × seed × full/dedup); ROC/PR; lưới 101 ngưỡng; recall theo technique cho T3 | FR-MDL-006/007 |
| Ablation | single, ensemble đều, ensemble tối ưu, bỏ từng mô hình (loo), trên T1 và T3 | FR-MDL-008 |
| Giải thích | TreeSHAP top-5 (xgb cho W, iforest cho L) cho các sự kiện có ensemble ≥ τens, kèm kiểm tra tính cộng (additivity) ghi trong `manifest.xai`; ứng viên ATT&CK theo thứ tự cấy (HIGH) > nhãn LMD (MEDIUM) > luật (LOW); diễn giải cho top-50 cảnh báo mỗi kịch bản | FR-XAI-001..004 |

## 5. Giải thích `configs/exp.yaml`

| Khóa | Ý nghĩa |
|---|---|
| `data_dir`, `work_dir` | Thư mục đầu vào (processed) và thư mục chứa các run trung gian |
| `seeds`, `online_seed` | Mặc định {13, 42, 2026}. `online_seed: auto` (mặc định của `exp.yaml`) = sau khi huấn luyện mọi seed, chọn seed có AUC-PR **validation** của ensemble cao nhất (trung bình các track có dương ở val; hòa → 42) và xuất mô hình của seed đó; kết quả ghi `manifest.online_seed` + một dòng `deviations`. Có thể đặt cố định 13/42/2026 (phải thuộc `seeds`). Chế độ auto giữ mô hình mọi seed trong RAM tới lúc chọn (code: `pipeline/models/select.py`) |
| `synthetic` | `true` nếu dữ liệu tổng hợp (được ghi vào manifest) |
| `git_commit` | `auto` (lấy từ `git rev-parse`) hoặc chuỗi cố định (demo dùng `demo000`) |
| `features.*` | Số chiều TF-IDF, n-gram, top event_code, top-200 tiến trình. `beth_flags` mặc định `false`: ml-service không nhận các cột `beth_*`, nên bật cờ này sẽ làm điểm trực tuyến của T2 lệch khỏi điểm tính trước. Chỉ bật khi đã làm báo cáo nghiên cứu riêng |
| `calibration.*` | Số phân vị (1001), ngưỡng số dương tối thiểu cho P1 (30), phân vị của P2 (0,99) |
| `ensemble.grid` | Các giá trị trọng số trong lưới |
| `models.<id>` | Siêu tham số; `enabled: false` → N/A `DISABLED_IN_CONFIG`. Mô hình chuỗi có thêm `max_epochs`, `patience`, `timeout_minutes` (30 phút/seed, vượt quá → dừng, dùng checkpoint tốt nhất, ghi `TIMEOUT` vào deviations) và `neg_stride` (lstm_sup: lấy 1/k số cửa sổ âm) |
| `xai.*` | Số đặc trưng top-k của SHAP, cỡ mẫu kiểm tra additivity, số cảnh báo đưa cho LLM (50), khoảng gom cảnh báo (60 s), tệp luật ATT&CK và `include_draft_rules` (chỉ `true` ở hồ sơ demo vì luật chưa được duyệt theo MAN-REV; nếu bật, deviations ghi rõ) |

`configs/exp.demo.yaml` giống hệt, chỉ khác: dữ liệu ở `data/processed-demo`, mô hình chuỗi chạy 3 epoch, `neg_stride: 4`, `synthetic: true`, `include_draft_rules: true`.

## 6. Diễn giải LLM (tùy chọn)

Nếu không có khóa, pipeline sinh bản mẫu xác định (`llm_model: "template"`) từ SHAP và technique; faithfulness được tính theo FR-XAI-004. Muốn gọi LLM thật lúc precompute, đặt biến môi trường trước khi `run`:

```bash
LLM_PROVIDER=gemini|groq|openrouter  LLM_MODEL=<tên mô hình>  LLM_API_KEY=<khóa>
```

Các tham số cố định: prompt `v1`, temperature 0,2, timeout 20 s, thử lại tối đa 1 lần. Đầu ra sai schema thì cảnh báo đó dùng bản mẫu. Khóa chỉ được đọc từ env, không bao giờ ghi vào log hay artifact (BR-13). Tạo khóa là bước thủ công của con người (MAN).

## 7. Mô hình chuỗi và Google Colab

**Cách khuyến nghị (2026-12-01):** notebook tự động `pipeline/notebooks/EndpointAD_full_pipeline.ipynb` – clone repo, tải
dữ liệu thật, build, run (online_seed auto), export, validate, verify, `tools/model_report.py`, lưu Drive `endpoint_data/`.
Người dùng chỉ nhập secret. Xem `TEAM_SETUP_TRAINING_GUIDE.md` §2. Notebook cũ `train_sequence.ipynb` (tải zip tay) vẫn giữ.


Điểm DeepLog và lstm_sup là **nhân quả**: mỗi sự kiện chỉ dùng tối đa 50 key quá khứ của cùng host, theo thứ tự (ts, event_uid). Nhờ vậy điểm tính trước khớp điểm trực tuyến trong ml-service, vốn dùng bộ đệm 50 key theo host. DeepLog cần ≥ 10 key trước sự kiện; lstm_sup cần đủ 50. Sự kiện chưa đủ lịch sử không có điểm chuỗi: mô hình đó bị loại khỏi ensemble của sự kiện (trọng số được chuẩn hóa lại) và khỏi metric của chính nó. Điều này được ghi trong `manifest.deviations`.

Trên dữ liệu thật (LMD-2023 ~1,75 triệu sự kiện), huấn luyện chuỗi trên CPU laptop có thể mất hàng giờ. Khi đó dùng Colab:

1. Mở `pipeline/notebooks/train_sequence.ipynb` trên Colab, chọn runtime High-RAM.
2. Tải lên `endpointad-src.zip` (`git archive -o endpointad-src.zip HEAD`) và `processed.zip` (nén `data/processed/`).
3. Chạy các ô theo thứ tự: cài thư viện → `pipeline.models run` → `export` → `validate_artifact` + `verify_metrics` → tải `<run_id>.tar.gz` và `.sha256` về.
4. Trên máy local: `tar -xzf <run_id>.tar.gz -C artifacts/`, rồi kiểm tra lại theo §3 bước 4 và nạp theo §3 bước 5.

Notebook chạy đúng CLI như máy local nên artifact vẫn đúng hợp đồng. Lưu ý: phiên bản scikit-learn/xgboost/torch trên Colab phải trùng `pipeline/requirements.txt`.

## 8. Thời gian dự kiến (CPU 8–20 luồng)

Đo thật 2026-12-01 (máy 16 luồng, 16 GB RAM): `pipeline.data build` trên LMD-2023 đầy đủ + EVTX thật = 90 giây.
`pipeline.models run` trên **1/5** LMD-2023 (350k sự kiện W), 2 seed, chuỗi 1 epoch = 5,6 phút; rf ≈ 35 s/seed, xgb ≈ 31 s/seed.
LMD-2023 đầy đủ **không chạy được trên máy 16 GB** (ma trận đặc trưng ~4 GB float32 + mô hình) → dùng Colab High-RAM.
Đặc trưng lưu float32 (`features.FEATURE_DTYPE`); PCA tự tính float64 theo lô để điểm không phụ thuộc cỡ lô.


| Cấu hình | Thời gian |
|---|---|
| Demo tổng hợp (≈100k sự kiện, 3 seed, chuỗi 3 epoch) | 4–6 phút |
| Dữ liệu thật, chỉ mô hình cổ điển, 3 seed | 20–60 phút (TF-IDF và rf tốn nhiều nhất) |
| Dữ liệu thật, thêm DeepLog + lstm_sup ≤ 10 epoch | 1–4 giờ trên CPU; Colab High-RAM nhanh hơn. Giới hạn 30 phút/seed/mô hình |
| `pytest pipeline/tests/models tools/tests` | ≈ 1–2 phút |

## 9. Xử lý lỗi theo mã

| Mã / lý do | Exit | Nguyên nhân | Cách sửa |
|---|---|---|---|
| `CONFIG_INVALID` | 2 | Thiếu `data_dir`/`work_dir`, khóa mô hình lạ, `online_seed` không nằm trong `seeds`, kiểu sai | Sửa lại YAML theo `configs/exp.yaml` |
| `DATA_SOURCE_MISSING` | 3 | Không có `track_W.parquet` và `track_L.parquet`. Nếu thiếu một track, track đó bị bỏ qua, kịch bản tương ứng N/A và validate sẽ FAIL | Chạy `pipeline.data build` hoặc `synth` |
| `DATA_SCHEMA_MISMATCH` | 4 | Thiếu cột bắt buộc hoặc thiếu một split | Đối chiếu PROCESSED_DATA_CONTRACT, chạy lại pipeline.data |
| `FEATURE_FORBIDDEN` | 7 | Một nhóm đặc trưng dùng trường cấm (BR-03) | Bỏ trường đó khỏi `FEATURE_SOURCES` |
| `ARTIFACT_INCOMPLETE` | 8 | `export` không tìm thấy run, hoặc `validate_artifact` FAIL | Chạy `run` trước; đọc các dòng FAIL để biết thiếu gì |
| `NO_POSITIVE_IN_TRAIN` | – | Mô hình có giám sát nhưng train không có nhãn dương (T2) | Đúng như thiết kế (SRS), không phải lỗi |
| `TORCH_UNAVAILABLE` | – | Chưa cài torch | Cài torch CPU (§1) hoặc chấp nhận N/A |
| `TRAIN_FAILED:<Lỗi>` | – | Mô hình bị lỗi khi huấn luyện; các mô hình khác vẫn chạy tiếp | Xem traceback trong log; tạm tắt bằng `enabled: false` |
| `INSUFFICIENT_SEQUENCE_LENGTH` | – | Không host nào ở val có đủ lịch sử key | Kiểm tra dữ liệu val; tắt mô hình chuỗi |
| `TIMEOUT` (deviations) | – | Mô hình chuỗi vượt `timeout_minutes` | Đã dùng checkpoint tốt nhất; tăng giới hạn hoặc chạy trên Colab |
| Additivity ≥ 1e-3 (log WARNING) | – | Phiên bản shap/xgboost bất thường | Kiểm tra `manifest.xai.additivity_max_error`, cài đúng phiên bản |
| Điểm ml-service lệch `predictions` | – | Phiên bản thư viện khác nhau, hoặc bật `beth_flags` | Cài đúng `pipeline/requirements.txt`; để `beth_flags: false` |

## 10. Phương án dự phòng (ghi vào `PRODUCT_STATUS.md` và báo cáo)

- Hết thời gian: `seeds: [42]` (n_seeds=1). `aggregate.n_seeds` sẽ ghi số seed thực tế, manifest.deviations ghi rõ.
- Mô hình lỗi/chậm: `models.<id>.enabled: false`. Mô hình đó thành N/A `DISABLED_IN_CONFIG` và bị loại khỏi lưới ensemble.
- Không có torch/GPU: bỏ mô hình chuỗi (N/A) hoặc huấn luyện trên Colab (§7).
- Không có khóa LLM: dùng bản mẫu `template` (mặc định), SHAP vẫn đầy đủ.
- Kết quả "quá đẹp" (F1 ≥ 0,99 hoặc AUC-ROC ≥ 0,999): kiểm tra rò rỉ (`leakage_report.json`, biến thể dedup) trước khi báo cáo. `tools/model_report.py` tự in cảnh báo này. Chạy thử trên 1/5 LMD-2023 thật cho T1 AUC-PR ≈ 1,0 với deeplog/lstm_sup/ensemble – nghi do tấn công LMD dồn thành các đợt liền nhau (chia `interleaved_blocks`) và nhịp thời gian khác biệt; phải ghi rõ trong báo cáo, chờ MAN-REV-005/006.

## 11. Kiểm thử

```bash
.venv/Scripts/python.exe -m pytest pipeline/tests/models tools/tests -q
.venv/Scripts/python.exe -m ruff check pipeline/models pipeline/xai pipeline/demo.py tools
```

Các test quan trọng: `test_no_forbidden_features`, `test_calibrate_does_not_read_test` (đầu độc test không làm đổi τ/ECDF/trọng số), `test_runtime_matches_precomputed` (sai số < 1e-6), `test_batch_size_does_not_change_scores`, `test_zero_denominator_is_na`, kiểm tra validate/verify trên artifact dựng từ fixture, và kiểm tra artifact demo nếu đã có trong `artifacts/`.
