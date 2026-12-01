# EndpointAD Lab

Phòng thí nghiệm phát hiện bất thường trên log endpoint (Windows Sysmon / Linux eBPF): benchmark + 6 mô hình + ensemble, giải thích SHAP/ATT&CK/LLM, dashboard SOC thời gian thực với phát lại và chèn tấn công.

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
