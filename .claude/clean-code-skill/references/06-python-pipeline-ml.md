# 06. Python: pipeline, ML Service và tools

Áp dụng cho `pipeline/`, `ml-service/`, `tools/`. Python 3.11; phụ thuộc cố định phiên bản trong `requirements.txt` (hoặc lock tương đương) và được ghi vào `manifest.json` (NFR-REP-001).

## Quy tắc chung

- Type hints đầy đủ; `@dataclass(frozen=True)` hoặc Pydantic cho cấu hình; YAML được kiểm theo `configs/schema/*.json`, sai → `CONFIG_INVALID`.
- Ngẫu nhiên tường minh: `rng = np.random.default_rng(seed)`, `torch.manual_seed(seed)`, `random_state=seed` cho scikit-learn/XGBoost. Seed ∈ {13, 42, 2026}; chấm điểm trực tuyến dùng mô hình seed 42.
- I/O bảng: Parquet nén zstd; JSON/CSV UTF-8 cho tệp nhỏ. Thời gian UTC mili giây.
- Mỗi bước CLI: đọc đầu vào → kiểm tồn tại/checksum/schema → tính bằng hàm thuần → ghi vào thư mục tạm → đổi tên nguyên tử. Lỗi giữa chừng không ghi đè kết quả cũ.
- Lỗi có mã SRS (`DATA_SOURCE_MISSING`, `DATA_SCHEMA_MISMATCH`, `CONFIG_INVALID`, `SPLIT_INFEASIBLE`, `INJECTION_TECHNIQUE_SEEN`, `FEATURE_FORBIDDEN`, `ARTIFACT_INCOMPLETE`); CLI in hướng dẫn sửa, thoát mã ≠ 0.
- Mô hình không đủ điều kiện → `status="N/A"` + lý do, các mô hình khác chạy tiếp. Vượt 30 phút/seed (mô hình chuỗi) → `TIMEOUT`, dùng checkpoint tốt nhất nếu có.
- Log có cấu trúc; không in bí mật, không in toàn bộ prompt LLM.
- Không đọc `data/raw` trong test; dùng fixture tổng hợp.

## CLI (theo SRS)

```
python -m pipeline.data build --config configs/bench.yaml
    ingest --source beth | lmd2023 | evtx_attack | atlasv2 --scenario s1
    normalize | window | split | dedup | inject --scenario T3 | leakage-check | datasheet
python -m pipeline.models run --config configs/exp.yaml
    features | train --family classic | train --family sequence | calibrate | ensemble
    evaluate | ablation | explain | attack-map | llm-precompute | export
make reproduce        # sinh lại mọi bảng/hình từ dữ liệu thô với seed đã ghi
```

## Tham chiếu nhanh thuật toán (giá trị chốt trong SRS)

| Bước | Quy định |
|---|---|
| FR-DAT-001 BETH | Đọc 3 tệp `labelled_{training,validation,testing}_data.csv`; giữ split gốc theo host; `label=evil`, `label_sus=sus`; → `beth_raw.parquet` |
| FR-DAT-002 LMD-2023 | Normal→0, EoRS/EoHT→1; giữ `label_class`; khớp số công bố ±1% (Normal 1.611.637; EoRS 110.746; EoHT 30.507) hoặc giải thích trong datasheet; → `lmd_raw.parquet`. ATLASv2: cùng hợp đồng đầu ra |
| FR-DAT-003 EVTX | Chỉ kênh Sysmon, Event ID có trong LMD-2023 (Bảng 77); gắn technique từ `configs/evtx_technique_map.csv` đã duyệt; tệp lỗi → bỏ qua + ghi tên; → `evtx_attack.parquet` |
| FR-DAT-004 normalize | Ánh xạ về `endpoint_event` (Mục 4.6); ts UTC ms; `event_uid` = SHA-256(`source_dataset|source_file|row_or_record_id`); thiếu `ts`,`host_id`,`os_family`,`log_channel`,`event_code` → loại, đếm `rejected_rows` theo lý do (≤ 0,5%/nguồn hoặc giải thích) |
| FR-DAT-005 ẩn danh | HMAC-SHA-256 với `ANON_KEY`, rút 8 hex, tiền tố `h_`/`u_`; không lưu bảng ánh xạ ngược |
| FR-DAT-006 window | Sắp (host_id, ts, event_uid); cửa sổ 50, bước 25 trong từng host và từng split; nhãn 1 nếu có ≥ 1 sự kiện nhãn 1; < 50 → 1 cửa sổ đệm `<PAD>`, `is_short=true` |
| FR-DAT-007 split | BETH `host_original`; LMD `chronological` 60/20/20; split < 1% tổng dương → `time_blocks` (10 khối liên tiếp, 6/2/2); không khả thi → `SPLIT_INFEASIBLE`; ghi `split_report.json` |
| FR-DAT-008 dedup | Khóa sự kiện = SHA-1 trường đặc trưng đã chuẩn hóa (bỏ ts và định danh); khóa cửa sổ = SHA-1 chuỗi `keys[]`; cờ `dup_in_train`; metric tính cả `full` và `dedup` |
| FR-DAT-009 inject T3 | Mặc định 3 lần/technique; dời thời gian sự kiện đầu vào thời điểm ngẫu nhiên (seed) trong khoảng test, giữ khoảng cách tương đối; thay host/user bằng host/user có trong test; `label=1`, `label_source=injected`; technique có trong train/val → `INJECTION_TECHNIQUE_SEEN` |
| FR-DAT-010 leakage | Bộ phân loại cấy vs benign trên đặc trưng phi nội dung (mẫu null 20 trường, độ dài chuỗi, Δt tới sự kiện trước cùng host, giờ trong ngày), 5-fold CV; AUC ≤ 0,75 PASS, ≤ 0,90 WARN, > 0,90 FAIL (giảm thiểu rồi chạy lại; vẫn FAIL → `leakage_flag=true`) |
| FR-DAT-011 datasheet | `datasheet.md`, `bench_stats.json`; mọi số sinh tự động; thiếu → "N/A" |
| FR-MDL-001 features | Chỉ fit trên train: (a) đặc trưng bảng; (b) TF-IDF n-gram ký tự 3–5 của `command_line`, 500 chiều; (c) độ hiếm cặp cha→con và `process_name` (log tần suất train); (d) log key = (`event_code`, `process_name` nếu trong top-200 train, ngược lại `OTHER`); lưu `feature_pipeline.joblib` |
| FR-MDL-002 classic | iforest (n_estimators=200, max_samples=256, contamination='auto'); pca (95% phương sai, điểm = sai số tái tạo bình phương, StandardScaler); rf (300, balanced_subsample, min_samples_leaf=2); xgb (400, max_depth=6, lr=0.1, subsample=0.8, scale_pos_weight=âm/dương, tree_method='hist'). RF/XGB trên T2 → N/A `NO_POSITIVE_IN_TRAIN` (trừ khi TBD-06 chốt dùng `sus`) |
| FR-MDL-003 sequence | DeepLog: embedding 32, LSTM 2×64, h=10, g=9, batch 1.024, Adam 1e-3, ≤ 10 epoch, chỉ cửa sổ train nhãn 0. lstm_sup: embedding 32, BiLSTM 64 + attention, cửa sổ 50, BCE pos_weight, batch 256, Adam 1e-3, ≤ 10 epoch, dừng sớm 3 epoch theo AUC-PR val. T2 lstm_sup → N/A |
| FR-MDL-004 calibrate | ECDF trên điểm validation (1.001 phân vị) → `score_norm` ∈ [0,1]; P1 (val ≥ 30 dương): τ tối đa F1; P2: τ = phân vị 99% (FPR mục tiêu 1%); T3 dùng τ của T1 |
| FR-MDL-005 ensemble | Trung bình có trọng số điểm chuẩn hóa của mô hình khả dụng; P1: lưới w ∈ {0, .25, .5, .75, 1}, chuẩn hóa tổng 1, tối đa AUC-PR val; P2: trọng số đều; mô hình N/A bị loại và chuẩn hóa lại |
| FR-MDL-006 evaluate | Precision, Recall, F1, FPR, Specificity, AUC-ROC, AUC-PR, Precision@100, thời gian train, thời gian suy luận/1.000 mẫu (trung vị 5 lần); T3 thêm Recall theo technique; đường ROC/PR + ma trận nhầm lẫn tại 101 ngưỡng 0,00–1,00 |
| FR-MDL-007 seeds | mean ± std, `n_seeds` thực tế, khóa `aggregate` |
| FR-MDL-008 ablation | Từng mô hình, ensemble đều, ensemble tối ưu, leave-one-out trên T1 và T3 → `ablation.json` |
| FR-MDL-009 export | `artifacts/<run_id>/` (run_id `yyyyMMdd-HHmm-<gitShort>`, contract 1.0) + `<run_id>.tar.gz` + SHA-256 |
| FR-XAI-001 SHAP | TreeSHAP XGBoost (T1, T3), Isolation Forest (T2); top-5 {feature, label_vi, value, contribution} cho sự kiện vượt τens; nhãn tiếng Việt từ `feature_labels.vi.json` |
| FR-XAI-002 ATT&CK | ≤ 3 ứng viên: cấy HIGH → nhãn gốc LMD MEDIUM (EoRS→T1210; EoHT→T1550.002, T1550.003) → `attack_rules.yaml` LOW → UNKNOWN; loại technique không có trong catalog |
| FR-XAI-003 LLM | Precompute top-50/kịch bản; prompt có `prompt_version`; input ≤ 4.000 token chỉ trường đã ẩn danh + top-5 SHAP + technique + điểm, không nhãn thật; temperature 0,2; output JSON `{summary (≤ 120 từ), reasons[], suggested_actions[], cited_features[]}`; timeout 20 giây; thử lại ≤ 1; sai schema → `LLM_OUTPUT_INVALID` không lưu; cache `(alert_id, prompt_version, llm_model)` |
| FR-XAI-004 faithfulness | \|cited ∩ top-5 SHAP\| / \|cited\|; cited rỗng → 0; < 0,6 → nhãn "Diễn giải có thể không bám sát" |

## Hợp đồng artifact (DR-03) – tệp bắt buộc

`manifest.json` (run_id, contract_version, created_at, git_commit, data_sha256{}, seeds[], libs{}, features[], policies{}) · `model_registry.json` ([{model_id, track, family, tau, policy, weights?, files[]}]) · `models/<track>/` (feature_pipeline.joblib, iforest.joblib, pca.joblib, rf.joblib, xgb.joblib, deeplog.pt, lstm_sup.pt, key_vocab.json, ecdf.json, ensemble.json) · `events/<scenario>.parquet` · `predictions/<scenario>.parquet` (event_uid, model_id, seed, score_raw, score_norm, is_anomaly) · `metrics.json` (per scenario/variant/model/seed + aggregate + per_technique) · `curves/<scenario>_<model>_{roc,pr}.csv` · `confusion_grid.csv` · `ablation.json` · `shap_topk.parquet` · `attack_candidates.parquet` · `llm_explanations.jsonl` · `bench_stats.json` · `leakage_report.json` · `split_report.json` · `datasheet.md` · `attack_library.json`.

## ML Service (FastAPI)

- Khởi động chỉ với thư mục artifact (`ARTIFACT_DIR=/artifacts`, chỉ đọc); không truy cập DB; không công bố cổng ra máy chủ; chỉ API nghiệp vụ gọi.
- `POST /predict {track, events[]}` → `predictions[]: {event_uid, scores{model: norm}, ensemble, is_anomaly, shap_top5, attack_candidates}`; dùng đúng feature pipeline, ECDF, trọng số, τ của artifact hoạt động. Track không có mô hình → `MODEL_NOT_AVAILABLE` 422.
- Mô hình chuỗi: bộ đệm 50 key gần nhất theo `host_id`; trả điểm DeepLog khi đủ h=10, lstm_sup khi đủ 50; chưa đủ → mô hình đó không tham gia ensemble của sự kiện, chuẩn hóa lại trọng số.
- `POST /explain` → `{llm_text, faithfulness, tokens, latency_ms}`; `GET /models` → registry đang tải, phiên bản artifact, trạng thái; `GET /health`.
- Hiệu năng: lô 50 sự kiện p95 ≤ 200 ms (mô hình bảng + ensemble). Nạp mô hình một lần khi start/reload, không mỗi request.
- LLM: tôn trọng `Retry-After` khi 429; hết hạn mức → ngừng gửi mới, trả `LLM_QUOTA_EXCEEDED`; khóa chỉ từ env.
- Log JSON có `traceId` nhận từ header của API (NFR-OBS-001).

## Kiểm tra trước khi báo xong (Python)

- [ ] `ruff check` và `ruff format --check` sạch; type hints đầy đủ.
- [ ] Seed tường minh; chạy lại cho cùng hash/kết quả.
- [ ] Không đọc test trong calibrate/ensemble; không trường cấm trong features.
- [ ] Lỗi dùng đúng mã SRS; không ghi đè kết quả cũ.
- [ ] N/A thay vì 0 khi không tính được.
- [ ] Mọi tham số chạy được ghi vào `manifest.json`.
