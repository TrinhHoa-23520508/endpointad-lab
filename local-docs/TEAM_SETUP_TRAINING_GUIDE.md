# Hướng dẫn cho thành viên nhóm: cài đặt → tải dữ liệu thật → huấn luyện → chọn mô hình tốt nhất → nạp vào dashboard

Tài liệu này dành cho người **không cần đọc code**. Làm theo đúng thứ tự. Phần chi tiết kỹ thuật nằm ở
`DATA_GUIDE.md` (dữ liệu) và `TRAINING_GUIDE.md` (mô hình); file này là đường đi ngắn nhất.

> **Nguyên tắc:** bạn chỉ phải (1) nhập khóa bí mật và (2) bấm chạy. Mọi bước còn lại đã được script/notebook tự làm.

---

## 0. Bức tranh tổng thể

```
 Dữ liệu thật                        Huấn luyện (Colab hoặc máy mạnh)                      Máy của bạn (Docker)
 ─────────────                       ─────────────────────────────────                     ────────────────────
 LMD-2023  (Google Drive tác giả) ─┐
 BETH      (Kaggle)               ─┼─► fetch_datasets ─► pipeline.data build ─► pipeline.models run
 EVTX-ATTACK-SAMPLES (GitHub)     ─┘                     (benchmark)            (6 mô hình × seed,
                                                                                 tự chọn seed tốt nhất)
                                                                                      │
                                                         export + validate + verify ◄─┘
                                                                  │
                                              <run_id>.tar.gz ────┴──► scripts/import_artifact.py ─► Dashboard
                                              (lưu ở Drive endpoint_data/artifacts)                   http://localhost:8080
```

| Thành phần | Ở đâu |
|---|---|
| Mã nguồn | GitHub `TrinhHoa-23520508/endpointad-lab` (nhánh `main`) |
| Dữ liệu tải về, benchmark, artifact đã huấn luyện | Google Drive thư mục chia sẻ **`endpoint_data/`** (`raw_cache/`, `processed/`, `artifacts/`) |
| Notebook tự động | `pipeline/notebooks/EndpointAD_full_pipeline.ipynb` |
| Script | `scripts/fetch_datasets.py`, `scripts/import_artifact.py`, `tools/model_report.py` |

---

## 1. Chuẩn bị một lần (mỗi thành viên)

### 1.1 Tài khoản và quyền

| Việc | Cách làm | Ghi chú |
|---|---|---|
| GitHub | Trưởng nhóm thêm bạn làm collaborator (nếu repo private) | Tạo *fine-grained token* chỉ đọc repo nếu chạy notebook với repo private |
| Kaggle | Đăng ký kaggle.com → mở https://www.kaggle.com/datasets/katehighnam/beth-dataset → bấm **Download** một lần (chấp nhận điều khoản) → *Settings → API → Create New Token* → tải `kaggle.json` | Trong `kaggle.json` có `username` và `key` |
| Google Drive | Mở link thư mục `endpoint_data` trưởng nhóm gửi → **Organize → Add shortcut → My Drive** | Để Colab thấy đường dẫn `/content/drive/MyDrive/endpoint_data` |
| `ANON_KEY` | Xin trưởng nhóm qua kênh riêng (không gửi trong nhóm chat công khai) | **Cả nhóm dùng CHUNG một giá trị**, nếu không host/user ẩn danh sẽ khác nhau giữa các lần chạy |

### 1.2 Phần mềm trên máy (để chạy dashboard)

| Phần mềm | Phiên bản | Kiểm tra |
|---|---|---|
| Git | bất kỳ | `git --version` |
| Docker Desktop (Windows/macOS) hoặc Docker Engine + Compose (Linux) | Compose v2 | `docker compose version` |
| Python | **3.12** | `py -3.12 --version` (Windows) / `python3.12 --version` |
| RAM trống | ≥ 6 GB cho Docker | ml-service ~1–2 GB, PostgreSQL, API |

Chỉ cần thêm Java 21/Maven/Node 20 nếu bạn **sửa** api/web (Docker tự build, không cần cài).

### 1.3 Lấy mã nguồn và chạy thử bản demo

```powershell
git clone https://github.com/TrinhHoa-23520508/endpointad-lab.git
cd endpointad-lab
scripts\ead.ps1 setup            # tạo .venv (Python 3.12), cài thư viện, tạo .env từ .env.example
```
Linux/macOS: `make venv && cp .env.example .env`.

Sửa `.env` (mở bằng Notepad/VS Code). Tối thiểu đổi: `POSTGRES_PASSWORD`, `JWT_SECRET`, `INGEST_TOKEN`, 3 mật khẩu `SEED_*`, `ANON_KEY` (giá trị chung của nhóm).
Sinh chuỗi ngẫu nhiên: `python -c "import secrets; print(secrets.token_urlsafe(48))"`.

```powershell
scripts\ead.ps1 demo-artifact    # ~5 phút: artifact demo tổng hợp (không cần dữ liệu thật)
scripts\ead.ps1 up               # docker compose up -d --build (lần đầu 5–15 phút)
scripts\ead.ps1 import artifacts\20261201-XXXX-demo000   # hoặc Admin → Nạp artifact trên web
```
Mở http://localhost:8080, đăng nhập `admin` / mật khẩu `SEED_ADMIN_PASSWORD` trong `.env`.

---

## 2. Cách A (khuyến nghị): một notebook làm hết trên Google Colab

1. Mở notebook trên Colab bằng một cú nhấp: <https://colab.research.google.com/github/TrinhHoa-23520508/endpointad-lab/blob/main/pipeline/notebooks/EndpointAD_full_pipeline.ipynb>
   (repo public nên không cần `GITHUB_TOKEN`). *File → Save a copy in Drive* nếu muốn lưu chỉnh sửa.
2. Bấm biểu tượng 🔑 **Secrets** ở thanh trái, thêm (và bật *Notebook access* cho từng secret):

   | Secret | Bắt buộc |
   |---|---|
   | `KAGGLE_USERNAME`, `KAGGLE_KEY` | có |
   | `ANON_KEY` | có (giá trị chung của nhóm) |
   | `GITHUB_TOKEN` | chỉ khi repo private |
   | `LLM_PROVIDER` (gemini/groq/openrouter), `LLM_MODEL`, `LLM_API_KEY` | không – để trống thì diễn giải dùng bản mẫu |

3. *Runtime → Change runtime type*: **CPU**, bật **High-RAM** nếu có (Colab Pro). GPU không cần (mô hình chuỗi chạy CPU).
4. Ô cấu hình đầu tiên: để `PROFILE = "full"` (đúng SRS) hoặc `"fast"` nếu dùng Colab miễn phí.
5. **Runtime → Run all**. Cho phép Colab truy cập Google Drive khi được hỏi.
6. Kết thúc: artifact nằm ở Drive `endpoint_data/artifacts/<run_id>.tar.gz` (+ `.sha256`, `-model_report.md`, hình ROC/PR) và được tải về máy.

Notebook **tiếp tục được**: nếu Colab ngắt, bấm *Run all* lại – bản nén dữ liệu (`raw_cache/`) và benchmark (`processed/processed-<mã>.tar`) được lấy lại từ Drive, không tải/dựng lại.

| Hồ sơ | Seeds | Mô hình chuỗi | Thời gian ước tính | RAM |
|---|---|---|---|---|
| `full` | 13, 42, 2026 | ≤10 epoch, giới hạn 30 phút/seed/mô hình | 3–6 giờ (High-RAM 8 CPU) | khuyến nghị ≥ 25 GB |
| `fast` | 42 | 3 epoch, giới hạn 15 phút | ~1–1,5 giờ | 12 GB (Colab miễn phí) – chưa đo trên Colab, xem §6 nếu hết RAM |

Thời gian đo thật trên máy nhóm (16 luồng, 1/5 dữ liệu LMD-2023, 2 seed): xem `PRODUCT_STATUS.md` nhật ký phiên 2026-12-01.

---

## 3. Cách B: chạy trên máy tính của bạn (cần ≥ 24 GB RAM cho LMD-2023 đầy đủ)

```powershell
# (1) Tải dữ liệu thật: LMD-2023 + BETH + EVTX  (cần KAGGLE_USERNAME/KAGGLE_KEY hoặc ~/.kaggle/kaggle.json)
$env:KAGGLE_USERNAME = "..."; $env:KAGGLE_KEY = "..."
scripts\ead.ps1 fetch-data
# (2) Xây benchmark (đọc ANON_KEY từ .env)                                   ~2 phút
scripts\ead.ps1 build-data
# (3) Huấn luyện + xuất artifact (configs/exp.yaml, online_seed: auto)       vài giờ
scripts\ead.ps1 train
# (4) Xem bảng so sánh + mô hình tốt nhất
scripts\ead.ps1 report <run_id>
# (5) Nạp vào dashboard đang chạy
scripts\ead.ps1 import artifacts\<run_id>
```
Linux/macOS: `make fetch-data build-data train`, `make report RUN=<run_id>`, `make import FILE=artifacts/<run_id>`.

Công cụ giải nén RAR cho LMD-2023: Windows 10/11 dùng `tar.exe` có sẵn; Linux `sudo apt-get install unrar`; macOS `brew install 7zip`.

---

## 4. Dữ liệu được tải về như thế nào (để kiểm tra khi có lỗi)

| Nguồn | Tải từ | Lấy gì | Đặt vào |
|---|---|---|---|
| LMD-2023 | Google Drive tác giả (repo GitHub `ChristosSmiliotopoulos/Lateral-Movement-Dataset--LMD_Collections` trỏ tới), tệp `LMD-2023/LMD-2023.rar` ~345 MB | Trong RAR lồng: `LMD-2023 [1.75M Elements] Checked/Labelled LMD-2023/LMD-2023 [1.75M Elements][Labelled]checked.csv` (~1 GB, 1.752.836 dòng). **Không** lấy "Labelled Subsets" (trùng dòng) hay bản Preprocessed | `data/raw/lmd2023/LMD-2023_1.75M_Labelled.csv` |
| BETH | Kaggle `katehighnam/beth-dataset` | `labelled_training_data.csv`, `labelled_validation_data.csv`, `labelled_testing_data.csv` | `data/raw/beth/` |
| EVTX-ATTACK-SAMPLES | `git clone --depth 1 https://github.com/sbousseaden/EVTX-ATTACK-SAMPLES` (GPL-3.0) | cả repo (278 tệp .evtx) | `data/raw/evtx_attack/` |

Sau khi tải, `data/raw/CHECKSUMS.txt` được ghi; lần `build` sau sẽ dừng nếu tệp bị đổi.

**Đặc điểm LMD-2023 thật đã xử lý trong code (2026-12-01):**
- Nhãn là số: `0` = Normal (1.611.619), `1` = EoRS (110.710), `2` = EoHT (30.507) – khớp số công bố trong ±0,1 %.
- Có 2 cột thời gian: `SystemTime` (đầy đủ ngày giờ) và `UtcTime` (chỉ "mm:ss.f") → pipeline tự chọn `SystemTime`.
- Trường không thuộc loại sự kiện được điền `"0"` (vd. CommandLine của Event 3) → coi là rỗng.
- **Mọi sự kiện tấn công nằm trong 2 ngày cuối** (6–8/12/2023) → không thể chia 60/20/20 theo thời gian mà val/test có đủ dương.
  Pipeline dùng dự phòng `interleaved_blocks` (100 khối liền nhau, gán 6/2/2 xen kẽ, khối có tấn công được gán riêng).
  Đây là **lệch SRS FR-DAT-007**, đã ghi vào `split_report.json`/datasheet, **chờ trưởng nhóm duyệt (MAN-REV-006)**.
  Muốn chạy SRS nghiêm ngặt: `configs/bench.yaml → track_w.split_fallback: none` (khi đó build dừng `SPLIT_INFEASIBLE`).

---

## 5. "Mô hình tốt nhất" được chọn như thế nào

Mỗi lần chạy huấn luyện **cả 6 mô hình** trên mỗi track, mỗi seed:

| Mô hình | Loại | Track W (LMD, T1/T3) | Track L (BETH, T2) |
|---|---|---|---|
| iforest | không giám sát | ✔ | ✔ |
| pca | không giám sát | ✔ | ✔ |
| rf | có giám sát | ✔ | N/A – BETH train không có nhãn evil (đúng SRS) |
| xgb | có giám sát | ✔ | N/A – như trên |
| deeplog | chuỗi, không giám sát | ✔ | ✔ |
| lstm_sup | chuỗi, có giám sát | ✔ | N/A – như trên |

Ba lớp "chọn tốt nhất", **đều chỉ dùng tập validation** (dùng test để chọn là rò rỉ – SRS cấm):

1. **Ngưỡng τ của từng mô hình** – F1 lớn nhất trên val (P1) hoặc phân vị 99 % điểm âm (P2).
2. **Trọng số ensemble** – lưới {0; 0,25; …; 1}, chọn bộ có AUC-PR val cao nhất.
3. **Seed đưa lên dashboard** – `online_seed: auto` (mặc định trong `configs/exp.yaml`): sau khi chạy mọi seed,
   chọn seed có AUC-PR val của ensemble cao nhất (hòa → 42). Ghi trong `manifest.json → online_seed` và `deviations`.

Báo cáo **trên test** (để viết báo cáo, không để chọn): `tools/model_report.py artifacts/<run_id>` in bảng
AUC-PR/AUC-ROC/F1/Precision/Recall/FPR (trung bình ± độ lệch qua seed) cho từng kịch bản T1/T2/T3 và dòng
"Mô hình tốt nhất theo kịch bản". Trên dashboard: trang **Mô hình**.

---

## 6. Xử lý sự cố

| Triệu chứng | Nguyên nhân | Cách sửa |
|---|---|---|
| `Thiếu token Kaggle` / 403 khi tải BETH | Chưa đặt secret hoặc chưa bấm chấp nhận điều khoản dataset | §1.1; kiểm tra lại `KAGGLE_USERNAME`/`KAGGLE_KEY` |
| `Không tải được LMD-2023.rar` | Google Drive giới hạn lượt tải tệp lớn | Đợi vài giờ, hoặc tải tay từ thư mục Drive tác giả rồi đặt vào `endpoint_data/raw_cache/LMD-2023.rar` (Colab) / `data/cache/LMD-2023.rar` (máy) và chạy lại |
| `Không có công cụ giải nén RAR` | Thiếu unrar/7z/bsdtar | §3 |
| `CONFIG_INVALID … ANON_KEY` | Chưa có ANON_KEY | Thêm secret / dòng trong `.env` |
| `DATA_SOURCE_MISSING … checksum` | Tệp trong `data/raw` đổi sau khi ghi CHECKSUMS | Xóa `data/raw/CHECKSUMS.txt` rồi `fetch-data` lại |
| `SPLIT_INFEASIBLE` | Đặt `split_fallback: none` | §4 |
| `leakage_verdict: FAIL` (adversarial AUC ≈ 1,0) | Sự kiện cấy từ EVTX khác nền LMD về trường rỗng/nhịp thời gian | **Không chặn chạy.** Ghi vào báo cáo, chờ MAN-REV-005. Kết quả T3 phải đọc kèm cảnh báo này |
| `MemoryError` / Colab "Your session crashed … RAM" | Ma trận đặc trưng LMD ~4 GB (float32) + mô hình | Bật High-RAM; hoặc `PROFILE="fast"`; hoặc tạm tắt mô hình nặng: `models.rf.enabled: false` trong `configs/exp.yaml` |
| Mô hình chuỗi ghi `TIMEOUT` | Vượt `timeout_minutes` | Đã dùng checkpoint tốt nhất – chấp nhận, hoặc tăng giới hạn |
| `validate_artifact` FAIL | Artifact thiếu tệp/sai hợp đồng | Đọc dòng FAIL; chạy lại `run` + `export` |
| Import báo `API chưa thấy <run_id>` | Artifact không nằm trong `./artifacts` mà docker mount | Giải nén vào `artifacts/` của repo (script làm tự động khi đưa `.tar.gz`) |
| Điểm trực tuyến lệch điểm tính trước | Phiên bản thư viện khác lúc huấn luyện | Colab/máy huấn luyện phải cài đúng `pipeline/requirements.txt`; ml-service dùng Python 3.12 |

---

## 7. Phân việc gợi ý trong nhóm

| Vai trò | Việc | Tài liệu |
|---|---|---|
| Trưởng nhóm | Giữ `ANON_KEY`, `.env` thật; duyệt `configs/attack_rules.yaml`, `configs/evtx_technique_map.csv`, báo cáo rò rỉ, chính sách chia `interleaved_blocks`; chốt TBD-01..03 | `PRODUCT_STATUS.md` §9, `DATA_GUIDE.md` §4 |
| Người chạy dữ liệu/mô hình | Chạy notebook (§2), đưa artifact lên Drive, gửi `model_report.md` | file này |
| Người demo | `scripts\ead.ps1 up` + `import` artifact mới nhất từ Drive, chạy Replay/Log Sender | `RUNBOOK.md` |
| Người viết báo cáo | Lấy bảng từ `model_report.md`, hình từ `<run_id>-figures/`, datasheet từ artifact | `TRAINING_GUIDE.md` §10 |

**Không bao giờ** commit `.env`, `kaggle.json`, `data/` hay `artifacts/` lên GitHub (đã có trong `.gitignore`).
