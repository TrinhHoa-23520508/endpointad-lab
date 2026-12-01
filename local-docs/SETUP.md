# Cài đặt môi trường – EndpointAD Lab

Nguồn: SRS 2.4–2.7, NFR-AVL-001, NFR-PRT-001; Planning MAN-ACC-001..006, MAN-DATA-001..006, Phụ lục A. Các lệnh phụ thuộc mã chưa tồn tại được đánh dấu **(dự kiến)** – khi cài đặt xong, cập nhật lệnh thật và bỏ nhãn.

## 1. Yêu cầu máy

| Thành phần | Yêu cầu |
|---|---|
| Máy chạy demo | ≥ 4 nhân CPU, **16 GiB RAM**, 20 GiB trống, không cần GPU |
| Hệ điều hành | Linux, Windows (WSL2) hoặc macOS có Docker; image `linux/amd64` (ghi chú riêng cho arm64) |
| Docker | Docker Desktop (Windows/macOS) hoặc Docker Engine + Compose plugin, bản ổn định hiện hành |
| Windows | Bật WSL2; tạo `%UserProfile%\.wslconfig` với `memory=8GB` trở lên cho máy 16 GiB |
| Phát triển api | JDK 21, Maven hoặc Gradle (wrapper trong `api/`) |
| Phát triển pipeline/ml-service | Python 3.11 |
| Phát triển web | Node.js LTS + npm |
| Trình duyệt | Chrome, Edge, Firefox (2 bản ổn định gần nhất), ≥ 1366×768 (demo 1920×1080) |
| Huấn luyện học sâu | Google Colab GPU (khuyến nghị, MAN-ACC-006) |

Kiểm tra: `docker compose version`, `docker run hello-world`, `java -version`, `python --version`, `node --version`. Ghi phiên bản Docker, HĐH, RAM vào bảng môi trường của nhóm (MAN-ACC-005).

## 2. Kho mã

- Kho riêng tư `endpointad-lab`, thư mục: `pipeline/`, `ml-service/`, `api/`, `web/`, `docs/`, `tools/`, `configs/` (MAN-ACC-001).
- `.gitignore` tối thiểu: `.env`, `data/`, `artifacts/`, `*.parquet`, `*.evtx`, `*.joblib`, `*.pt` (giữ ngoại lệ cho `data/raw/CHECKSUMS.txt`).
- Nhánh `main` bảo vệ: PR + 1 người duyệt.

## 3. Biến môi trường (`.env`)

Sao chép `.env.example` → `.env`. **Không commit `.env`**; gửi qua kênh riêng tư (MAN-ACC-004); ghi người giữ/ngày tạo (không ghi giá trị) vào `docs/secrets_owner.md`.

Mẫu `.env.example` (Planning Phụ lục A.1):

```dotenv
# ---- PostgreSQL ----
POSTGRES_DB=endpointad
POSTGRES_USER=endpointad
POSTGRES_PASSWORD=<đặt mật khẩu mạnh>

# ---- API (Spring Boot) ----
JWT_SECRET=<openssl rand -base64 48>
INGEST_TOKEN=<openssl rand -hex 24>
SEED_ADMIN_PASSWORD=<>=10 ký tự, có chữ và số>
SEED_ANALYST_PASSWORD=<...>
SEED_VIEWER_PASSWORD=<...>
ML_SERVICE_URL=http://ml:8000
ML_TIMEOUT_MS=200

# ---- Pipeline / ML Service ----
ANON_KEY=<openssl rand -base64 48>
ARTIFACT_DIR=/artifacts
LLM_PROVIDER=gemini            # gemini | groq | openrouter  (TBD-02)
LLM_MODEL=<tên mô hình chép từ bảng điều khiển>
LLM_API_KEY=<khóa API - KHÔNG commit>
LLM_FALLBACK_PROVIDER=groq
LLM_FALLBACK_API_KEY=<...>
```

Sinh giá trị (do con người chạy):

```bash
openssl rand -base64 48   # JWT_SECRET, ANON_KEY (khóa JWT ≥ 256 bit – NFR-SEC-001)
openssl rand -hex 24      # INGEST_TOKEN (32–64 ký tự)
```

Kiểm tra: `docker compose config` không báo thiếu biến; `git status` không hiện `.env`.

Ràng buộc: tên tài khoản seed (đề xuất `admin`, `analyst`, `viewer`) 3–32 ký tự `[a-z0-9._-]`; mật khẩu 10–128 ký tự, có chữ và số. API tự tạo 3 tài khoản này khi DB chưa có người dùng (FR-AUT-004).

## 4. Dữ liệu (bước thủ công – con người làm)

Dữ liệu thô nằm ở `data/raw/<source>/`, **không** vào Git, không nộp. AI không tự tải hay chấp nhận giấy phép.

```bash
# BETH (MAN-DATA-001) – cần Kaggle token (MAN-ACC-002)
export KAGGLE_API_TOKEN=<token>          # hoặc ~/.kaggle/kaggle.json (chmod 600)
kaggle datasets download -d katehighnam/beth-dataset -p data/raw/beth --unzip
wc -l data/raw/beth/labelled_*_data.csv

# EVTX-ATTACK-SAMPLES (MAN-DATA-004) – GPL-3.0
git clone --depth 1 https://github.com/sbousseaden/EVTX-ATTACK-SAMPLES data/raw/evtx_attack
git -C data/raw/evtx_attack rev-parse HEAD >> docs/data_sources.md

# LMD-2023 (MAN-DATA-002): theo README kho tác giả
# https://github.com/ChristosSmiliotopoulos/Lateral-Movement-Dataset--LMD_Collections
# → data/raw/lmd2023/ ; kiểm Normal 1.611.637 / EoRS 110.746 / EoHT 30.507 (±1%)
# Nếu không dùng được → TBD-01 = ATLASv2 (MAN-DATA-003, arXiv:2401.01341, một kịch bản single-host s1–s4)

# Checksum (MAN-DATA-005) – CHECKSUMS.txt được commit, dữ liệu thì không
find data/raw -type f \( -name "*.csv" -o -name "*.evtx" -o -name "*.zip" \) \
  -exec sha256sum {} \; | sort -k2 > data/raw/CHECKSUMS.txt
```

Bố cục mong đợi:

```
data/raw/beth/labelled_training_data.csv
data/raw/beth/labelled_validation_data.csv
data/raw/beth/labelled_testing_data.csv
data/raw/lmd2023/...            (CSV gán nhãn; EVTX nếu có)
data/raw/evtx_attack/...        (bản clone)
data/raw/CHECKSUMS.txt
```

`docs/data_sources.md` ghi: tên, URL thật, ngày tải, người tải, giấy phép, yêu cầu trích dẫn, commit (nếu git).

## 5. Chạy toàn hệ thống (NFR-AVL-001)

```bash
cp .env.example .env              # rồi điền giá trị (con người)
mkdir -p artifacts                # đặt artifacts/<run_id>/ vào đây
docker compose up -d --build      # lần đầu ≤ 10 phút; có image ≤ 2 phút
docker compose ps                 # db, ml, api, web đều healthy
```

Sức khỏe: API `GET /actuator/health` = UP; ML `GET /health` (chỉ trong mạng Docker). Mở dashboard theo cổng của `web` trong `docker-compose.yml` (sơ đồ SRS ghi 8080/8081 – chốt khi viết compose, cập nhật ở đây). Swagger UI: `/swagger-ui.html`.

Sau khi lên: đăng nhập ADMIN → Quản trị → Nạp artifact (chọn `run_id`) → kiểm trang So sánh khớp `metrics.json`.

Máy yếu: chỉ chạy `web` + `api` trỏ tới `db`/`ml` trên máy demo cùng LAN (MAN-ACC-005 dự phòng).

## 6. Phát triển từng khối (dự kiến)

### pipeline (Python 3.11)

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r pipeline/requirements.txt
python -m pipeline.data build --config configs/bench.yaml
python -m pipeline.models run --config configs/exp.yaml
python tools/validate_artifact.py artifacts/<run_id>
python tools/verify_metrics.py artifacts/<run_id>
ruff check pipeline tools && ruff format --check pipeline tools
pytest pipeline
```

Mô hình chuỗi trên Colab (MAN-ACC-006): thư mục Drive riêng tư `EndpointAD/`, tải `windows.parquet`, từ điển key, cấu hình; mở `pipeline/notebooks/train_sequence.ipynb`, chọn GPU, ghi loại GPU vào `manifest.json`; lưu checkpoint mỗi epoch; tải trọng số về `artifacts/` rồi chạy `evaluate` trên máy chính.

### ml-service

```bash
pip install -r ml-service/requirements.txt
ARTIFACT_DIR=./artifacts/<run_id> uvicorn app.main:app --port 8000   # chạy từ ml-service/
pytest ml-service
```

### api (Java 21)

```bash
cd api
./mvnw spotless:apply
./mvnw verify            # test + Testcontainers (cần Docker) + JaCoCo
./mvnw spring-boot:run   # cần PostgreSQL 16 (docker compose up -d db)
```

### web

```bash
cd web
npm ci
npm run dev              # Vite; proxy /api và /ws tới api
npm run lint && npm run test
npm run build            # kiểm: grep khóa LLM trong dist/ phải rỗng
```

Trước khi API thật sẵn sàng: mock từ `docs/openapi.yaml` bằng Prism (MAN-SYS-001), ví dụ `npx @stoplight/prism-cli mock docs/openapi.yaml`.

### Kiểm tra gộp

```bash
make check       # lint + test mọi khối + 4 kiểm thử toàn vẹn (dự kiến)
make reproduce   # sinh lại mọi bảng/hình từ dữ liệu thô (dự kiến)
```

## 7. LLM (MAN-ACC-003, TBD-02)

- Tạo khóa ở Google AI Studio (Gemini API); chép **tên mô hình chính xác** từ bảng điều khiển vào `LLM_MODEL` (không chép từ hướng dẫn cũ).
- Ghi RPM/RPD vào `docs/llm_quota.md`; nhu cầu: 50 diễn giải × 3 kịch bản = 150 lời gọi tạo sẵn + 100 dự phòng khi demo.
- Khóa dự phòng Groq hoặc OpenRouter; thử một lời gọi qua ML Service với mỗi khóa.
- Không có khóa dùng được → tắt FR-XAI-003 (Medium), giữ SHAP, ghi rõ trong báo cáo.
