# DATA_GUIDE – Tải dữ liệu và xây benchmark (`pipeline.data`)

Tài liệu cho người chạy pipeline dữ liệu (FR-DAT-001..011). Bước đánh dấu **[MAN]** chỉ con người làm được (chấp nhận giấy phép, tạo token, duyệt); AI/script không làm thay.

Hợp đồng đầu ra: `docs/contracts/PROCESSED_DATA_CONTRACT.md`. Mã nguồn: `pipeline/data/`. Cấu hình: `configs/bench.yaml` (kiểm theo `configs/schema/bench.schema.json`).

## 0. Hai cách chạy

> Tải tự động cả 3 nguồn: `python scripts/fetch_datasets.py` (hoặc `scripts\ead.ps1 fetch-data`; trên Colab: notebook
> `pipeline/notebooks/EndpointAD_full_pipeline.ipynb`). Hướng dẫn cho thành viên: `TEAM_SETUP_TRAINING_GUIDE.md`.
> Các mục §2–§4 dưới đây mô tả cách làm tay và cách loader xử lý.

| Cách | Lệnh | Khi nào |
|---|---|---|
| Dữ liệu tổng hợp | `.venv/Scripts/python.exe -m pipeline.data synth --out data/processed --seed 42` | Demo, CI, khi chưa tải dataset. Chạy khoảng 10–40 giây, không cần mạng hay ANON_KEY |
| Dữ liệu thật | `.venv/Scripts/python.exe -m pipeline.data build --config configs/bench.yaml` | Sau khi làm xong các bước §1–§4 |

Cả hai lệnh ghi vào cùng `data/processed/` theo cùng hợp đồng. Dữ liệu tổng hợp có `bench_stats.json.synthetic = true` và datasheet ghi "DỮ LIỆU DEMO TỔNG HỢP". Artifact tạo từ dữ liệu này phải có `manifest.synthetic = true`.

## 1. Chuẩn bị chung

1. Cài phụ thuộc của pipeline.data. Gói `python-evtx` dùng để đọc tệp `.evtx`:
   ```
   .venv/Scripts/python.exe -m pip install -r pipeline/requirements-data.txt
   ```
2. **[MAN]** Đặt khóa ẩn danh trong `.env`, hoặc đặt biến môi trường trước khi chạy:
   ```
   # PowerShell
   $env:ANON_KEY = "<chuỗi bí mật do trưởng nhóm giữ>"
   # Git Bash
   export ANON_KEY="<chuỗi bí mật>"
   ```
   Thiếu `ANON_KEY` thì lệnh dừng với `CONFIG_INVALID`. Giữ khóa cố định giữa các lần chạy để `host_id`/`user` ổn định. Không commit khóa (BR-13).
3. Cấu trúc thư mục: thư mục `data/` đã nằm trong `.gitignore` và không được commit (BR-02).
   ```
   data/raw/
     beth/          labelled_training_data.csv, labelled_validation_data.csv, labelled_testing_data.csv
     lmd2023/       *.csv (có thể nằm trong thư mục con)
     evtx_attack/   bản clone EVTX-ATTACK-SAMPLES (giữ nguyên cây thư mục)
     atlasv2/       (chỉ dùng nếu TBD-01 chọn ATLASv2)
     CHECKSUMS.txt  (tùy chọn) dòng "sha256  đường_dẫn_tương_đối_từ_data/raw"
   ```

## 2. BETH (track L, kịch bản T2) – FR-DAT-001

1. **[MAN]** Đăng nhập Kaggle và chấp nhận điều khoản của dataset `katehighnam/beth-dataset`. Tạo API token (Account → Create New Token), rồi đặt `kaggle.json` vào `%USERPROFILE%\.kaggle\` (Windows) hoặc `~/.kaggle/`.
2. Tải và giải nén:
   ```
   .venv/Scripts/python.exe -m pip install kaggle
   kaggle datasets download -d katehighnam/beth-dataset -p data/raw/beth --unzip
   ```
3. Chỉ giữ lại 3 tệp `labelled_*_data.csv` trong `data/raw/beth/`. Có thể xóa các tệp DNS và tệp chưa gán nhãn.
4. Các tệp phải có đủ cột: `timestamp, processId, threadId, parentProcessId, userId, mountNamespace, processName, hostName, eventId, eventName, stackAddresses, argsNum, returnValue, args, sus, evil`. Thiếu cột thì dừng với `DATA_SCHEMA_MISMATCH`.

Cách pipeline xử lý BETH:
- Split gốc theo tệp: training → train, validation → val, testing → test. Split này chia theo host.
- `label = evil`; `label_class` ∈ benign/sus/evil.
- `ts = anchor_utc + timestamp` (giây tương đối). `anchor_utc` lấy từ `configs/bench.yaml` và chỉ là mốc quy ước, đã ghi trong datasheet.
- Các ID gốc bị loại. Thay vào đó pipeline giữ cờ `beth_pid_le2`, `beth_ppid_le2`, `beth_uid_lt1000`, `beth_mnt_host`.
- Train và val không có `evil`, nên các mô hình có giám sát (rf/xgb/lstm_sup) trên T2 nhận N/A `NO_POSITIVE_IN_TRAIN` (TBD-06).

## 3. LMD-2023 (track W, kịch bản T1) – FR-DAT-002

1. **[MAN]** Đọc điều kiện sử dụng trong repo của tác giả: <https://github.com/ChristosSmiliotopoulos/Lateral-Movement-Dataset--LMD_Collections>.
   Repo **không ghi giấy phép** – ghi rõ trong datasheet/báo cáo; chỉ dùng cho học thuật, không phát tán lại.
2. Tải về (đã kiểm 2026-12-01): repo GitHub chỉ còn tệp thông báo, dữ liệu chuyển sang Google Drive
   <https://drive.google.com/drive/folders/1PkJiGpD0Kn1rV8GC9m2b_eWvqQTSa1eH> → `LMD-2023/LMD-2023.rar` (~345 MB, id
   `1ApiVzhAYv1ARRoCzDOIR6UhTjqn7lKh6`). RAR này chứa 3 RAR lồng (1.75M / 1.87M / 2.3M Elements). SRS dùng bản **1.75M**:
   `LMD-2023 [1.75M Elements] Checked/Labelled LMD-2023/LMD-2023 [1.75M Elements][Labelled]checked.csv` (1,07 GB,
   1.752.836 dòng, 93 cột). Chỉ đặt **đúng tệp này** vào `data/raw/lmd2023/` (glob `**/*.csv` sẽ đọc mọi CSV – các
   "Labelled Subsets" là bản trùng). `scripts/fetch_datasets.py` làm đúng việc này.
   Đặc điểm bản thật: nhãn số `0/1/2` = Normal/EoRS/EoHT; `SystemTime` đầy đủ còn `UtcTime` chỉ "mm:ss.f" (loader tự chọn
   cột có ngày giờ đầy đủ); trường không thuộc loại sự kiện điền `"0"`/`"-"` (loader coi là rỗng); tấn công dồn ở 2 ngày cuối.
3. Giả định của loader (`pipeline/data/lmd.py`):
   - Đọc mọi `*.csv` theo glob `track_w.files` (mặc định `**/*.csv`).
   - Tên cột được chấp nhận ở nhiều biến thể: hoa/thường, dấu cách, `_`, và tiền tố `EventData.` / `System.`. Ví dụ `EventID`/`Event ID`/`event_id`, `UtcTime`/`SystemTime`/`TimeCreated`, `Computer`/`hostname`. Bắt buộc phải có EventID, thời gian và Computer.
   - Cột nhãn là một trong: `Label`, `Labels`, `Class`, `Category`, `AttackType`, `Tag`. Giá trị chứa "eors" được hiểu là EoRS, chứa "eoht" là EoHT, "normal"/"benign" là Normal. Giá trị khác bị loại và đếm vào `rejected_rows.unknown_label`.
   - Normal → 0; EoRS/EoHT → 1. `attack_technique` lấy theo nhãn gốc: EoRS → T1210, EoHT → T1550.002 (nguồn `lmd_label`).
   - Datasheet so số lượng với số công bố (Normal 1.611.637; EoRS 110.746; EoHT 30.507, sai lệch cho phép ±1%) và ghi rõ "khớp" hoặc "LỆCH – cần giải thích".
4. Nếu tên cột thật khác các biến thể trên, lệnh dừng với `DATA_SCHEMA_MISMATCH` và in danh sách cột. Thêm bí danh vào `CANONICAL_ALIASES` (`pipeline/data/sysmon.py`) hoặc `LABEL_ALIASES` (`lmd.py`) rồi chạy lại.

Chia tập (FR-DAT-007): chia theo thời gian 60/20/20 trên toàn track W. Nếu một split có ít hơn 1% tổng số dương, pipeline tự chuyển sang `time_blocks`: 10 khối liên tiếp, 6/2/2 khối, chọn cách gán để tỷ lệ dương nhỏ nhất giữa các split là lớn nhất. Nếu vẫn không đạt và `track_w.split_fallback: interleaved_blocks` (mặc định trong `configs/bench.yaml`), pipeline dùng dự phòng thứ 3: `split_blocks` (100) khối liền nhau, khối có dương và khối chỉ âm được gán riêng theo mẫu 6/2/2 lặp lại. **LMD-2023 thật cần bước này** (cả 2 cách đầu đều SPLIT_INFEASIBLE; kết quả thật: train 1.051.699 / 71.103 dương, val 350.568 / 35.057, test 350.569 / 35.057). Đây là lệch SRS, ghi trong `split_report.json → deviation`, chờ MAN-REV-006. Đặt `split_fallback: none` để dừng `SPLIT_INFEASIBLE` như SRS.

## 4. EVTX-ATTACK-SAMPLES (nguồn cấy T3) – FR-DAT-003, FR-DAT-009

1. Clone repo:
   ```
   git clone --depth 1 https://github.com/sbousseaden/EVTX-ATTACK-SAMPLES data/raw/evtx_attack
   ```
   **[MAN]** Đọc LICENSE của repo.
2. **[MAN – TBD-03 / MAN-REV-003]** Duyệt `configs/evtx_technique_map.csv`. Tệp này là **bản nháp, chưa duyệt**. Ngày 2026-12-01 mọi đường dẫn đã được đối chiếu với repo thật và đọc thử được (5 technique bật: T1003.001, T1218.011, T1547.001, T1112, T1047 → 90 sự kiện cấy với repeats=3).
   - Mỗi dòng gồm `sample_file` (đường dẫn tương đối trong `data/raw/evtx_attack/`), `technique_id`, `include` (yes/no), `status`, `reviewed_by`.
   - Chọn 4–6 technique **không** có trong LMD-2023. Không chọn T1210, T1550.002, T1550.003: nếu chọn, chúng bị loại với `INJECTION_TECHNIQUE_SEEN`; nếu mọi technique đều bị loại thì lệnh dừng.
   - Chỉ người duyệt điền `reviewed_by`.
3. Cách pipeline xử lý mẫu EVTX:
   - Chỉ giữ kênh `Microsoft-Windows-Sysmon/Operational` và các Event ID có xuất hiện trong track W.
   - Tệp lỗi hoặc không tồn tại bị bỏ qua, ghi tên vào log và datasheet. Nếu không đọc được mẫu nào thì dừng với `DATA_SOURCE_MISSING`.
   - Cấy (FR-DAT-009): mỗi mẫu được cấy `repeats` lần (mặc định 3) vào khoảng thời gian test của track W, trên một host test chọn ngẫu nhiên theo seed. Có thể giới hạn bằng `inject.hosts`.
   - Mốc bắt đầu được lấy theo thời điểm của một sự kiện thật của host đó, để giữ nhịp ngày. Khoảng cách tương đối giữa các sự kiện trong mẫu được giữ nguyên.
   - `user` được thay bằng user chính của host trong test.
   - Mọi sự kiện cấy có `label = 1`, `label_source = injected`, `split = test`, `scenario = T3`.
   - `source_file` có dạng `<mẫu>#rep<k>`, nên mỗi lần lặp có event_uid riêng.

## 5. ATLASv2 (dự phòng TBD-01)

Chỉ dùng khi nhóm chốt bỏ LMD-2023 (MAN-DATA-002/003). Loader hiện **chưa cài đặt**: `track_w.source: atlasv2` sẽ dừng với `CONFIG_INVALID` và thông báo rõ. Nếu cần cài:
1. **[MAN]** Tải ATLASv2 từ trang phát hành của tác giả (xem bài báo ATLASv2) và đặt log Sysmon của kịch bản s1 vào `data/raw/atlasv2/`.
2. Cài `pipeline/data/atlasv2.py`: đọc log Sysmon qua `map_sysmon`, gán nhãn 1 cho sự kiện thuộc khoảng thời gian tấn công của s1, `source_dataset = "atlasv2"`. Giữ nguyên hợp đồng đầu ra.

## 6. Chạy build và kiểm checksum

```
# (tùy chọn) tạo CHECKSUMS.txt lần đầu sau khi tải xong – Git Bash:
cd data/raw && find beth lmd2023 -type f -name "*.csv" -exec sha256sum {} \; > CHECKSUMS.txt && cd ../..
# chạy
.venv/Scripts/python.exe -m pipeline.data build --config configs/bench.yaml
```

- Nếu có `checksums`, mọi tệp được liệt kê phải tồn tại và khớp SHA-256. Tệp thiếu hoặc lệch thì dừng với `DATA_SOURCE_MISSING`.
- `bench/data_sha256.json` ghi hash tổng hợp của từng nguồn: `{lmd2023, beth, evtx_attack}`. Giá trị này được chép vào `manifest.data_sha256`.
- Lệnh ghi ra thư mục tạm, xong mới đổi tên nguyên tử thành `data/processed/`. Nếu lỗi giữa chừng, đầu ra cũ được giữ nguyên.
- Cùng dữ liệu, cùng ANON_KEY và cùng seed thì cho cùng kết quả.

## 7. Đầu ra

| Tệp | Nội dung | Kích thước ước tính (thật / tổng hợp) |
|---|---|---|
| `track_W.parquet` | Sự kiện LMD-2023 (`scenario=T1`, split train/val/test) | ~1,75 triệu dòng, ~80–150 MB / 60k dòng, ~3,6 MB |
| `track_L.parquet` | Sự kiện BETH (`scenario=T2`, split gốc) | ~1,14 triệu dòng, ~60–100 MB / 40k dòng, ~2,5 MB |
| `injected_T3.parquet` | Sự kiện cấy (`scenario=T3`) | vài trăm đến vài nghìn dòng / 291 dòng |
| `bench/bench_stats.json` | Số sự kiện, dương, host, thời gian theo nguồn và split; lớp nhãn; event_category; tỷ lệ trùng; bản ghi bị loại | |
| `bench/leakage_report.json` | Các kiểm: split_disjoint, event_uid_unique, injected_only_in_test, injection_technique_unseen, adversarial_auc (PASS ≤ 0,75 < WARN ≤ 0,90 < FAIL); `reviewed_by: null` | |
| `bench/split_report.json` | `T1` (`time_60_20_20` hoặc `time_blocks_10_6_2_2` + ranh giới), `T2` (`original_by_host` + host) | |
| `bench/datasheet.md` | Nguồn, URL, giấy phép, checksum, số liệu, chính sách chia, rò rỉ, ATT&CK, giới hạn | |
| `bench/attack_library.json` | Chuỗi tấn công mẫu (offset_ms, không có host/ts) cho FR-RPL-002 | |
| `bench/attack_catalog.json` | Danh mục technique (id, tên, tactic, URL) | |
| `bench/data_sha256.json` | Hash dữ liệu theo nguồn | |

Cột trong parquet: theo ARTIFACT_CONTRACT §5, cộng thêm `source_file`, `row_id`, `dup_in_train` (FR-DAT-008, chỉ True ở dòng test trùng train), và 4 cờ `beth_*` (chỉ có trong track L).

Sự kiện T3 dùng khi đánh giá = `track_W[split=test]` (gắn lại `scenario=T3`) ∪ `injected_T3`.

Ngoài phạm vi của `pipeline.data` theo hợp đồng hiện tại: cửa sổ FR-DAT-006 (`windows.parquet`). Phần này do `pipeline.models` tự dựng từ parquet đã xử lý.

## 8. Xử lý sự cố theo mã lỗi

Mỗi mã lỗi cho một mã thoát khác 0 riêng, và không lỗi nào ghi đè đầu ra cũ.

| Mã (exit) | Nguyên nhân thường gặp | Cách sửa |
|---|---|---|
| `CONFIG_INVALID` (2) | Thiếu `ANON_KEY`; `bench.yaml` sai schema (seed ∉ {13, 42, 2026}, tỷ lệ chia cộng ≠ 1); thiếu `python-evtx`; `evtx_technique_map.csv` thiếu cột hoặc có technique lạ; chọn `atlasv2` khi loader chưa cài | Đọc dòng "Hướng sửa" trong log; sửa `.env`/YAML; cài `pipeline/requirements-data.txt` |
| `DATA_SOURCE_MISSING` (3) | Thiếu tệp trong `data/raw/<source>/`; checksum lệch; không đọc được mẫu EVTX nào | Tải lại theo §2–§4 (MAN-DATA); kiểm tra đường dẫn trong bảng ánh xạ |
| `DATA_SCHEMA_MISMATCH` (4) | CSV thiếu cột bắt buộc hoặc tên cột lạ; không tìm thấy cột nhãn LMD; trường bắt buộc rỗng sau ánh xạ | Xem danh sách cột được in ra; thêm bí danh (§3.4) |
| `SPLIT_INFEASIBLE` (5) | Track W không có dương, hoặc dương dồn vào một đoạn thời gian | Kiểm tra nhãn; chờ MAN-REV-006 |
| `INJECTION_TECHNIQUE_SEEN` (6) | Mọi technique cấy đều đã xuất hiện ở train/val (ví dụ chỉ chọn T1210) | Chọn technique khác trong bảng ánh xạ (TBD-03) |

Cảnh báo không dừng lệnh:
- Mẫu EVTX bị bỏ qua: tên được ghi trong log và datasheet.
- `adversarial_auc` = WARN/FAIL: theo SRS, cần giảm thiểu bằng cách đồng bộ định dạng trường và căn lại thời gian rồi chạy lại. Nếu vẫn FAIL thì `leakage_flag = true` và chờ MAN-REV-005.
- Số lượng LMD lệch quá 1%: phải giải thích trong báo cáo.

## 9. Dữ liệu tổng hợp (`synth`) mô phỏng gì

- **Track W**: Sysmon giả lập trên 8 host (6 máy trạm, 1 máy chủ tệp, 1 máy quản trị) trong 3 ngày, khoảng 60k sự kiện.
  - Khoảng 3% là dương: 170 chuỗi di chuyển ngang. EoRS gồm psexec, wmic process call create, sc create; EoHT gồm wmiexec/smbexec kiểu impacket.
  - Trong các chuỗi có xen sự kiện trông bình thường (svchost DNS, conhost, image load).
  - Có hoạt động quản trị hợp lệ giống tấn công (PsExec/wmic/Invoke-Command từ ADM-01, PSEXESVC trên máy chủ, svchost/MsMpEng truy cập lsass, OneDrive ghi Run key) làm âm khó.
- **Track L**: eBPF kiểu BETH trên 9 host (5 train, 2 val, 2 test), 40k sự kiện. Train và val không có `evil`. Ở test có phiên SSH của kẻ tấn công: wget/chmod/miner/kết nối pool.
- **T3**: 12 mẫu tổng hợp của 6 technique (T1003.001, T1059.001, T1547.001, T1218.011, T1021.002, T1112), mỗi mẫu cấy 3 lần, tổng 291 sự kiện.
- Kiểm nhanh khi phát triển (không phải kết quả chính thức):
  - RF trên T1 test: F1 ≈ 0,73, AUC ≈ 0,97.
  - IsolationForest trên đặc trưng độ hiếm: AUC ≈ 0,83 (T1) và 0,88 (T2).
  - Mô hình có giám sát gần như bỏ sót các technique T3 chưa thấy, đúng như mục đích của kịch bản T3.
  - Rò rỉ: AUC 0,83, kết luận WARN.
- Bản ghi thô đi qua đúng bộ ánh xạ của dữ liệu thật (`map_sysmon`, `map_beth`). Khóa ẩn danh cố định là `demo`.

## 10. Kiểm thử

```
.venv/Scripts/python.exe -m pytest pipeline/tests/data -q
.venv/Scripts/ruff.exe check pipeline/data pipeline/common pipeline/tests/data
```

Test chỉ dùng fixture tổng hợp và không đọc `data/raw`. Các nhóm test:
- Toàn vẹn: `test_split_disjoint`, `test_injected_only_in_test`.
- Loader BETH/LMD/EVTX.
- Ánh xạ Sysmon (Bảng 77), ẩn danh HMAC, công thức event_uid.
- Chia tập và dự phòng `time_blocks`, cấy và `INJECTION_TECHNIQUE_SEEN`.
- Luật ATT&CK.
- Ghi nguyên tử, build đầu-cuối (EVTX được giả lập), và từng mã lỗi.
