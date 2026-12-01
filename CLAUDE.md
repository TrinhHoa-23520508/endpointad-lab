# EndpointAD Lab – hướng dẫn cho phiên AI

Đồ án UIT: phát hiện bất thường log endpoint. Khối: `pipeline/` (Python, benchmark + mô hình + artifact), `ml-service/` (FastAPI nội bộ), `api/` (Spring Boot 3, Java 21, PostgreSQL 16), `web/` (React 18 + TS + Vite). Chạy bằng `docker compose`.

Đọc theo thứ tự khi bắt đầu phiên:
1. `local-docs/PRODUCT_STATUS.md` – đang ở đâu, việc tiếp theo, nhật ký phiên.
2. `local-docs/README.md` – bản đồ tài liệu; `local-docs/SRS_DIGEST.md` – yêu cầu (nguồn sự thật gốc: `local-docs/SRS_EndpointAD_Lab.pdf`).
3. `docs/contracts/*.md` + `api/src/main/resources/db/migration/` – hợp đồng giữa các khối (không đổi âm thầm).
4. `.claude/clean-code-skill/SKILL.md` – quy tắc code + quy trình 8 bước; `local-docs/SKILL_FEATURE_WORKFLOW.md` – quy trình làm một FR.
5. `docs/team/TEAM_PLAN.md` – phân vùng sở hữu khi chạy nhiều agent.

Lệnh nhanh (Windows: `scripts\ead.ps1 <lệnh>`; Linux: `make <lệnh>`): `setup`, `demo-artifact`, `up`, `check`, `validate <run_id>`, `send-logs`, `fetch-data`, `build-data`, `train`, `report <run_id>`, `import <tệp>`.
Dữ liệu thật + huấn luyện cho thành viên: `local-docs/TEAM_SETUP_TRAINING_GUIDE.md` (notebook Colab `pipeline/notebooks/EndpointAD_full_pipeline.ipynb`; dữ liệu/artifact dùng chung ở Google Drive `endpoint_data/`; mã ở GitHub `TrinhHoa-23520508/endpointad-lab`).
Python dùng `.venv` (3.12 dev; image ml cũng 3.12 để khớp phiên bản pickle huấn luyện – lệch SRS 3.11, xem `docs/team/COORDINATION.md`). Cổng: web 8080, api 8081, ml 8000 (nội bộ).

Không làm bước MAN-* (giấy phép, khóa thật, ký duyệt, chốt TBD, tag `results-v1`). Không commit/push nếu người dùng không yêu cầu. **Không thêm dòng `Co-Authored-By` (Claude hay AI nào) vào commit message, không thêm dòng "Generated with Claude Code" vào PR** – tác giả commit chỉ là người dùng. Cuối phiên cập nhật `local-docs/PRODUCT_STATUS.md`.
