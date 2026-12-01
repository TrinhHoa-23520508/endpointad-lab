# Hợp đồng dữ liệu đã xử lý (`pipeline.data` → `pipeline.models`)

Producer: `python -m pipeline.data build --config configs/bench.yaml` (dữ liệu thật) hoặc `python -m pipeline.data synth --out data/processed --seed 42` (dữ liệu tổng hợp cho demo/CI).
Consumer: `python -m pipeline.models run --config configs/exp.yaml`.

Thư mục `data/processed/` (không commit):

| Tệp | Nội dung |
|---|---|
| `track_W.parquet` | Mọi sự kiện track W (LMD-2023 hoặc ATLASv2 hoặc synthetic) có `split` ∈ train/val/test, `scenario = T1` |
| `track_L.parquet` | Mọi sự kiện BETH (hoặc synthetic Linux) có `split` gốc, `scenario = T2` |
| `injected_T3.parquet` | Chỉ sự kiện cấy EVTX (đã gán host/user test, dời thời gian vào khoảng test T1), `split = test`, `scenario = T3`, `label = 1`, `label_source = injected`, `attack_technique`, `attack_tactic` |
| `bench/bench_stats.json`, `bench/leakage_report.json`, `bench/split_report.json`, `bench/datasheet.md`, `bench/attack_library.json`, `bench/attack_catalog.json` | Định dạng y hệt ARTIFACT_CONTRACT §8, §13, §14 – được `export` chép nguyên vào artifact |
| `bench/data_sha256.json` | `{source_dataset: sha256}` → `manifest.data_sha256` |

Sự kiện T3 khi đánh giá = `track_W[split=test]` (gắn lại `scenario=T3`) ∪ `injected_T3`.

Cột: đúng bảng ARTIFACT_CONTRACT §5 (cùng tên, kiểu), cộng các cột dẫn xuất chỉ dùng cho BETH: `beth_pid_le2` (bool), `beth_ppid_le2` (bool), `beth_uid_lt1000` (bool), `beth_mnt_host` (bool), và `source_file` (string), `row_id` (int64) để truy vết. Đã ẩn danh `host_id`/`user` bằng HMAC-SHA256(`ANON_KEY`) cắt 8 hex (synthetic dùng khóa cố định `demo`).

Trường cấm làm đặc trưng (BR-03, kiểm bằng `test_no_forbidden_features`): `event_uid, host_id, raw_message, label, label_class, label_source, attack_technique, attack_tactic, source_dataset, split, scenario, track, source_file, row_id` và các ID tiến trình/luồng/GUID gốc (đã bị loại khỏi parquet).

Dữ liệu tổng hợp (`synth`) phải mô phỏng hợp lý: track W ~60.000 sự kiện Sysmon (8 host, 3 ngày, ~3% dương: chuỗi lateral movement EoRS/EoHT kiểu psexec/wmic/pass-the-hash), track L ~40.000 sự kiện eBPF (BETH-like, train không có dương → T2 rf/xgb N/A), injected ~300 sự kiện của ≥ 6 technique (T1003.001, T1059.001, T1547.001, T1218.011, T1021.002, T1112) không xuất hiện ở train/val. Cùng seed → cùng tệp (byte-identical parquet không bắt buộc, nhưng giá trị trùng).
