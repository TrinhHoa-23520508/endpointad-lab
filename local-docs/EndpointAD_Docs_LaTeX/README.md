# Tài liệu đồ án EndpointAD Lab (LaTeX)

Gồm 2 dự án LaTeX độc lập (mỗi thư mục upload thẳng lên Overleaf được):

| Thư mục     | Tài liệu                                                    |
|-------------|-------------------------------------------------------------|
| `srs/`      | Đặc tả Yêu cầu Phần mềm (SRS) – nguồn sự thật khi triển khai |
| `planning/` | Kế hoạch thực hiện & danh mục bước thủ công (MAN-xxx)        |

## Biên dịch
- **Bắt buộc dùng XeLaTeX** (font TeX Gyre Termes / Latin Modern Mono, hỗ trợ tiếng Việt).
- Overleaf: Menu → Settings → Compiler: **XeLaTeX**. Biên dịch 2 lần để cập nhật mục lục.
- Máy cục bộ: `xelatex main.tex && xelatex main.tex` trong từng thư mục. MiKTeX: cập nhật gói (`miktex packages update`) nếu gặp lỗi `You can't use elax after 	he` (fancyvrb mới hơn LaTeX kernel). Bản PDF SRS đã biên dịch được chép ra `local-docs/SRS_EndpointAD_Lab.pdf`.
- SRS dùng thêm gói `pgf-umlsd` (sơ đồ tuần tự); Planning dùng `pgfgantt`. Cả hai có sẵn trên TeX Live/Overleaf.

## Cần điền trước khi nộp (MAN-DOC-001 / TBD-04)
Trong `srs/main.tex` và `planning/main.tex`, sửa các dòng có `% TODO`:
`\FacultyName`, `\FacultyShort`, `\CourseCode`, `\CourseName`, `\Lecturer`, `\GroupName`, `\Members`.

## Sơ đồ
- `srs/figures/*.pdf` được sinh từ mã Graphviz trong `srs/figures/src/*.dot`. Riêng sơ đồ triển khai (Hình 6) từ v1.1 vẽ bằng TikZ trong `srs/figures/fig_arch_tikz.tex`.
  Sửa sơ đồ: chỉnh tệp `.dot` rồi chạy `dot -Tpdf ten.dot -o ../ten.pdf`.
- Sơ đồ ngữ cảnh (TikZ), sơ đồ tuần tự (pgf-umlsd) và Gantt (pgfgantt) nằm trực tiếp trong mã `.tex`.

## Cấu trúc SRS
Chương 1–6 (Giới thiệu, Tổng quan, 58 FR trong 14 nhóm tính năng, Yêu cầu dữ liệu, Giao diện ngoài,
21 NFR) + Phụ lục A–I (Thuật ngữ, Mô hình phân tích, 14 Use Case, Metric & giao thức thực nghiệm,
Ma trận truy vết, TBD, 14 Business Rule, Ranh giới, Nghiệm thu & quản lý thay đổi).
