# EndpointAD Lab

Phòng thí nghiệm phát hiện bất thường trên log endpoint (Windows Sysmon / Linux eBPF): benchmark + 6 mô hình + ensemble, giải thích SHAP/ATT&CK/LLM, dashboard SOC thời gian thực với phát lại và chèn tấn công.

## Kiến trúc tổng quan

```mermaid
flowchart LR
    subgraph Client["Người dùng"]
        Browser["Trình duyệt<br/>Dashboard SOC"]
        Sender["Log Sender<br/>tools/log_sender.py"]
    end

    subgraph Compose["docker compose (máy cục bộ)"]
        Web["web · nginx :8080<br/>React 18 + TS + Vite<br/>11 trang, ECharts"]
        API["api · Spring Boot 3 :8081<br/>Java 21 · JWT · REST /api/v1<br/>STOMP /ws · Flyway"]
        ML["ml · FastAPI :8000 (nội bộ)<br/>/predict · /explain · /reload<br/>TrackScorer (6 mô hình + ensemble)"]
        DB[("db · PostgreSQL 16<br/>sự kiện, dự đoán, cảnh báo,<br/>giải thích, replay, audit")]
        Vol[/"./artifacts (volume chỉ đọc)<br/>&lt;run_id&gt;/ models, predictions,<br/>metrics, SHAP, manifest"/]
    end

    subgraph Offline["Huấn luyện ngoại tuyến (Colab / máy mạnh)"]
        Data["Dữ liệu thật<br/>LMD-2023 · BETH · EVTX-ATTACK-SAMPLES"]
        PData["pipeline.data build<br/>ánh xạ · ẩn danh · chia · cấy T3"]
        PModel["pipeline.models run/export<br/>iforest · pca · rf · xgb · deeplog · lstm_sup<br/>ensemble · SHAP · ATT&CK"]
        Drive[("Google Drive<br/>endpoint_data/")]
    end

    LLM["Nhà cung cấp LLM<br/>(tùy chọn)"]

    Browser -- "HTTP :8080" --> Web
    Web -- "proxy /api, /ws" --> API
    Sender -- "POST /api/v1/ingest<br/>(INGEST_TOKEN)" --> API
    API -- "JDBC" --> DB
    API -- "HTTP /predict (≤100 sự kiện, 200 ms)<br/>dự phòng PRECOMPUTED → UNSCORED" --> ML
    API -- "nạp artifact (DuckDB → COPY)" --> Vol
    ML -- "nạp mô hình" --> Vol
    ML -. "diễn giải" .-> LLM
    API -- "STOMP: cảnh báo, sự kiện,<br/>tiến độ replay" --> Web

    Data --> PData --> PModel
    PModel -- "&lt;run_id&gt;.tar.gz" --> Drive
    Drive -- "scripts/import_artifact.py" --> Vol
```

| Khối | Thư mục | Vai trò |
|---|---|---|
| web | `web/` | Dashboard React (Tổng quan, Cảnh báo, Host, Mô hình, ATT&CK, Phát lại, Upload, Benchmark, Quản trị…); nginx phục vụ tệp tĩnh và proxy `/api`, `/ws` sang api |
| api | `api/` | Nghiệp vụ: xác thực JWT + vai trò, ingest log, chấm điểm qua ml (có dự phòng), engine cảnh báo, replay + chèn tấn công, upload CSV, nạp artifact, audit, đẩy realtime STOMP |
| ml | `ml-service/` | Chấm điểm trực tuyến bằng đúng mã `pipeline.models.runtime` lúc huấn luyện (điểm online = điểm tính sẵn), SHAP top-5, diễn giải LLM |
| db | PostgreSQL 16 | Lược đồ `api/src/main/resources/db/migration/` |
| pipeline | `pipeline/`, `tools/`, `scripts/` | Benchmark + huấn luyện + xuất artifact theo `docs/contracts/ARTIFACT_CONTRACT.md` |

Hợp đồng giữa các khối: `docs/contracts/` (API, ML service, artifact, dữ liệu đã xử lý).

## Chạy MVP nhanh (dữ liệu tổng hợp)

```powershell
# Windows PowerShell (Linux/WSL: make setup / make demo-artifact / make up)
powershell -ExecutionPolicy Bypass -File scripts\ead.ps1 setup          # tạo .venv, cài thư viện, tạo .env
powershell -ExecutionPolicy Bypass -File scripts\ead.ps1 demo-artifact  # sinh artifacts/<run_id>-demo000 (vài phút)
powershell -ExecutionPolicy Bypass -File scripts\ead.ps1 up             # docker compose up -d --build
```

Mở http://localhost:8080 → đăng nhập `admin` (mật khẩu `SEED_ADMIN_PASSWORD` trong `.env`) → **Quản trị → Nạp artifact** → chọn run_id demo → Nạp. Sau đó đăng nhập `analyst` để dùng Phát lại / Chèn tấn công. Bắn log trực tiếp: `scripts\ead.ps1 send-logs`.

Swagger: http://localhost:8081/swagger-ui.html

## Dữ liệu thật và huấn luyện

- **Bắt đầu ở đây (thành viên nhóm):** `local-docs/TEAM_SETUP_TRAINING_GUIDE.md` – chỉ cần nhập khóa bí mật rồi chạy
  notebook Colab `pipeline/notebooks/EndpointAD_full_pipeline.ipynb` ([mở trên Colab](https://colab.research.google.com/github/TrinhHoa-23520508/endpointad-lab/blob/main/pipeline/notebooks/EndpointAD_full_pipeline.ipynb)) (tải dữ liệu thật → huấn luyện → chọn mô hình tốt nhất
  → xuất artifact lên Google Drive `endpoint_data/`), sau đó `scripts\ead.ps1 import <run_id>.tar.gz`.
- Lệnh máy local: `scripts\ead.ps1 fetch-data | build-data | train | report <run_id> | import <tệp>`
- Tải và gộp dữ liệu: `local-docs/DATA_GUIDE.md`
- Huấn luyện, đánh giá, xuất artifact: `local-docs/TRAINING_GUIDE.md`
- Cài đặt / vận hành / kiểm thử: `local-docs/SETUP.md`, `local-docs/RUNBOOK.md`, `local-docs/TESTING.md`

## Tài liệu

`local-docs/README.md` (bản đồ), `local-docs/SRS_DIGEST.md` (yêu cầu), `docs/contracts/` (hợp đồng giữa các khối), `local-docs/PRODUCT_STATUS.md` (tiến độ).
