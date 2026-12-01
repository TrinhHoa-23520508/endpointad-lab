# ML Service (FastAPI)

Dịch vụ chấm điểm nội bộ, chỉ `api` gọi tới (hợp đồng: `docs/contracts/ML_SERVICE_CONTRACT.md`). Lõi chấm điểm là `pipeline.models.runtime.TrackScorer`. ML Service chỉ bọc lớp này: không tự cài lại ECDF, ensemble hay SHAP (FR-ING-003). Dịch vụ không truy cập DB và không mở cổng ra máy chủ trong compose.

## Chạy cục bộ

```bash
# từ thư mục gốc repo, đã có .venv (pip install -r pipeline/requirements.txt -r ml-service/requirements-dev.txt)
python -m pipeline.demo --out artifacts          # tạo artifact demo (nếu chưa có)
cd ml-service
PYTHONPATH=..:. ARTIFACT_DIR=../artifacts uvicorn app.main:app --port 8000
```

PowerShell: `$env:PYTHONPATH="..;."; $env:ARTIFACT_DIR="..\artifacts"; uvicorn app.main:app --port 8000`

Docker: `docker compose build ml && docker compose up -d ml`. Build context là thư mục gốc repo. Image dùng `python:${PYTHON_VERSION}-slim`, mặc định 3.12 để khớp Python lúc huấn luyện artifact (`manifest.json` → `libs.python`). Đây là sai khác với SRS (3.11) và lead đã chốt. Image cài đúng phiên bản trong `pipeline/requirements.txt` (scikit-learn, xgboost bản `xgboost-cpu` cùng số phiên bản, torch 2.15.0 CPU) để nạp được pickle và `.pt`. Nếu artifact được huấn luyện lại trên 3.11: `docker compose build --build-arg PYTHON_VERSION=3.11 ml`.

## Biến môi trường

| Biến | Ý nghĩa |
|---|---|
| `ARTIFACT_DIR` | Thư mục chứa nhiều `<run_id>/` (compose: `/artifacts`, chỉ đọc) |
| `ACTIVE_RUN_ID` | Tùy chọn. Nếu trống, dịch vụ chọn run_id mới nhất (theo tên) có `manifest.json` hợp lệ |
| `LLM_PROVIDER` / `LLM_MODEL` / `LLM_API_KEY` | Nhà cung cấp chính: `gemini` \| `groq` \| `openrouter`. Để trống model thì dùng mặc định |
| `LLM_FALLBACK_PROVIDER` / `LLM_FALLBACK_MODEL` / `LLM_FALLBACK_API_KEY` | Nhà cung cấp dự phòng, chỉ được thử khi nhà cung cấp chính lỗi |

Khóa chỉ được đọc từ env (`.env`). Khóa không bao giờ xuất hiện trong log hay response. Khi không có khóa, `/explain` trả 503 `LLM_UNAVAILABLE`.

## Endpoint

| Method | Path | Mô tả |
|---|---|---|
| GET | `/health` | `{status, run_id, artifact, tracks, llm{provider, configured}}`. Luôn trả 200, kể cả khi chưa có artifact |
| POST | `/predict` | `{track, run_id?, events[≤500]}` → `{run_id, track, tau_ens, predictions[]}`. Lỗi: 400 `INPUT_INVALID`, 409 `RUN_MISMATCH`, 422 `MODEL_NOT_AVAILABLE` |
| POST | `/explain` | Diễn giải LLM (prompt `v1` tiếng Việt, temperature 0,2, input ≤ 4.000 token, timeout 20 giây). Kết quả kèm `faithfulness`. Lỗi: 503 `LLM_UNAVAILABLE`, 429 `LLM_QUOTA_EXCEEDED` (kèm `Retry-After`), 502 `LLM_OUTPUT_INVALID` (sau khi đã thử lại 1 lần) |
| GET | `/models` | Registry, `loaded` theo track, `contract_version`, `synthetic` |
| POST | `/reload` | `{run_id}`: nạp xong toàn bộ rồi mới hoán đổi nguyên tử. Nếu lỗi, dịch vụ giữ bản cũ và trả 422 `ARTIFACT_INCOMPLETE` |

Mọi lỗi có dạng `{code, status, message, details, traceId}`. Header `X-Trace-Id` được nhận từ request và trả lại trong response. Nếu request không có, dịch vụ tự sinh. Log ở dạng JSON trên stdout và không chứa sự kiện thô, prompt hay khóa.

## Kiểm thử và đo hiệu năng

```bash
python -m pytest ml-service/tests          # test tích hợp với artifact thật tự bỏ qua nếu chưa có artifacts/
ruff check ml-service && ruff format --check ml-service
python ml-service/bench_predict.py --batch 100 --runs 50              # chạy in-process
python ml-service/bench_predict.py --url http://localhost:8000        # đo trên dịch vụ đang chạy
```

Kết quả đo gần nhất: trong container, HTTP, track W/T1, artifact `20261129-1906-demo000`, cả stack chạy song song, `OMP_NUM_THREADS=2`.

| Lô | p50 | p95 |
|---|---|---|
| 20 | 111 ms | 145 ms |
| 50 | 127 ms | 159 ms |
| 100 | 149 ms | 177 ms |
| 500 | 355 ms | 411 ms |

Nếu không giới hạn luồng (mặc định theo 20 lõi của VM), lô 50 có p95 ≈ 274 ms, nên image đặt `OMP_NUM_THREADS`/`MKL_NUM_THREADS`/`OPENBLAS_NUM_THREADS=2`. Có thể ghi đè bằng env. Chạy kiểm khớp điểm trong image:
`docker run --rm -v ./artifacts:/artifacts:ro -v ./ml-service/tests:/srv/ml-service/tests:ro endpointad-ml python tests/parity_check.py`
