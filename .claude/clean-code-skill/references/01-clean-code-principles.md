# 01. Nguyên tắc clean code

Mọi ví dụ lấy từ miền EndpointAD Lab để áp dụng ngay. Áp dụng cho cả Java (api), Python (pipeline, ml-service, tools) và TypeScript (web).

## 1. Đặt tên

- Tên trả lời được "cái này là gì / làm gì" mà không cần đọc thân hàm.
- Dùng đúng thuật ngữ SRS, thống nhất mọi khối:

| Khái niệm SRS | Tên trong code | Không dùng |
|---|---|---|
| Sự kiện chuẩn hóa `endpoint_event` | `Event`, `EndpointEvent` | `Log`, `Record`, `Entry` |
| Cảnh báo | `Alert` | `Incident`, `Detection`, `Finding` |
| Điểm của một mô hình cho một sự kiện | `Prediction` | `Result`, `Score` (làm tên class) |
| Thư mục kết quả có phiên bản | `Artifact`, `ArtifactImport`, `runId` | `Bundle`, `Package` |
| Danh sách mô hình khả dụng | `ModelRegistry`, `modelId` | `ModelList` |
| Phiên phát lại | `ReplaySession` | `Playback`, `Simulation` |
| Job upload | `UploadJob` | `Task`, `ImportJob` |
| Technique ứng viên | `AttackCandidate` | `Tag`, `Label` |
| Nhánh dữ liệu | `track` = `W` / `L` | `os`, `branch` |
| Kịch bản | `scenario` = `T1`/`T2`/`T3`/`LIVE`/`UPLOAD-<jobId>` | `dataset`, `mode` |
| Ngưỡng | `tau`, `tauEns` (Java/TS), `tau`, `tau_ens` (Python) | `cutoff`, `limit` |
| Biên mức độ | `margin` (m) | `ratio` |
| Nguồn điểm | `scoreSource` ∈ `ONLINE`, `PRECOMPUTED`; `scoreStatus` ∈ `SCORED`, `PENDING`, `UNSCORED` | `fromCache` |

- Giữ nguyên tên trường của hợp đồng dữ liệu (`event_uid`, `host_id`, `os_family`, `log_channel`, `event_code`, `label_source`, `split`...) ở tầng lưu trữ/JSON; ánh xạ sang camelCase trong Java/TS ở một nơi (DTO/mapper), không đổi nghĩa.
- Đơn vị nằm trong tên khi có thể nhầm: `predictTimeoutMs`, `explainTimeoutSeconds`, `groupingWindowSeconds`, `maxBatchBytes`, `maxUploadRows`, `windowSize`, `windowStep`.
- Boolean bắt đầu bằng `is/has/can`: `isAnomaly`, `isShort`, `dupInTrain`/`is_dup_in_train`, `hasLeakageFlag`. Tránh phủ định kép.
- Không dùng `Manager`, `Helper`, `Util`, `Data`, `Info`, `Processor` chung chung làm tên class/module.

Sai và đúng:

```java
String calc(double s, double t, double[] b)
```

```java
Severity classifySeverity(double ensembleScore, double tauEns, SeverityBoundaries boundaries)
```

```python
def proc(df, c): ...
```

```python
def build_windows(events: pd.DataFrame, window: WindowConfig) -> pd.DataFrame: ...
```

## 2. Hàm và phương thức

- Một hàm một mức trừu tượng. Hàm điều phối (ví dụ `run_build(config)`) chỉ gọi các bước; hàm chi tiết không trộn I/O với tính toán.
- Độ dài mục tiêu < 20 dòng; > 30 dòng phải tách.
- Tối đa 3 tham số. Từ 4 trở lên gom thành `record` (Java), `@dataclass(frozen=True)` (Python), kiểu object (TS).
- Không tham số boolean rẽ nhánh hành vi: tách `trainClassic()` / `trainSequence()` thay vì `train(isSequence)`.
- Early return; tối đa 2 cấp lồng.
- Hàm hoặc đổi trạng thái hoặc trả giá trị.

```java
Severity classifySeverity(double ensembleScore, double tauEns, SeverityBoundaries boundaries) {
    double margin = (ensembleScore - tauEns) / (1 - tauEns);
    if (margin < boundaries.low()) {
        return Severity.LOW;
    }
    if (margin < boundaries.medium()) {
        return Severity.MEDIUM;
    }
    if (margin < boundaries.high()) {
        return Severity.HIGH;
    }
    return Severity.CRITICAL;
}
```

Quy tắc nâng mức (tối thiểu HIGH khi có technique tin cậy HIGH thuộc Credential Access hoặc Lateral Movement – FR-ING-005) là một hàm riêng có tên, không nhét thêm nhánh vào hàm trên.

## 3. Kiểu dữ liệu

- Value object bất biến cho khái niệm nhỏ có ràng buộc: `SeverityBoundaries(b1, b2, b3)` kiểm tra `0 < b1 < b2 < b3 < 1` trong constructor; `GroupingWindow(seconds)` kiểm tra 10–600; `ReplaySpeed` ∈ {1, 10, 50, 100}; `Seed` ∈ {13, 42, 2026}.
- Enum cho miền đóng: `Severity`, `AlertStatus`, `UploadJobState`, `ReplayState`, `ScoreSource`, `Confidence` (HIGH/MEDIUM/LOW/UNKNOWN), `Track`, `ThresholdPolicy` (P1/P2), `LeakageVerdict` (PASS/WARN/FAIL).
- Không primitive obsession: không truyền `String status` hay `int speed` khắp nơi.
- Constructor đảm bảo đối tượng hợp lệ ngay khi tạo.
- Python: `@dataclass(frozen=True)` hoặc Pydantic model (FastAPI) cho cấu hình và DTO; type hints đầy đủ; không dùng `dict` không kiểu xuyên module.
- TypeScript: `strict: true`; kiểu sinh từ OpenAPI; union literal cho enum (`type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL'`); không `any`.

## 4. Xử lý lỗi

- Dùng đúng mã lỗi SRS Mục 3.18 (xem `local-docs/SRS_DIGEST.md` §8). Không tự đặt mã mới khi SRS đã có; nếu cần mã mới, đề xuất thay đổi theo Phụ lục I.3.
- Java: exception nghiệp vụ mang mã (`AlertInvalidStateException` → `ALERT_INVALID_STATE` 409). Ánh xạ sang Problem Details (RFC 9457) ở **một** `@RestControllerAdvice`. Định dạng: `{ "code", "status", "message", "details": [{field, reason}], "traceId" }`.
- 401 cho thiếu/sai xác thực, 403 `ACCESS_DENIED` (ghi audit, không đổi dữ liệu), 404 `NOT_FOUND`.
- Python pipeline: exception có mã (`PipelineError(code="DATA_SOURCE_MISSING", ...)`), CLI in hướng dẫn sửa và thoát mã khác 0. **Không ghi đè benchmark/artifact cũ khi lỗi**: ghi vào thư mục tạm rồi đổi tên nguyên tử khi xong.
- Lỗi theo bản ghi (ingest, upload) không làm hỏng bản ghi hợp lệ khác: gom vào `rejected[]` / báo cáo lỗi theo dòng.
- Không bắt `Exception` rộng rồi bỏ qua. Nếu bắt thì ghi log có ngữ cảnh (traceId) và ném lại hoặc chuyển đổi.
- Trạng thái dữ liệu (N/A, TIMEOUT, UNSCORED) không phải lỗi API: biểu diễn bằng trường trạng thái + lý do.

## 5. Phụ thuộc, thời gian, ngẫu nhiên

- Java: inject qua constructor, trường `final`, không field injection. `Clock` được inject cho mọi logic thời gian (gom cảnh báo 60 giây, khóa đăng nhập 5 phút, hết hạn token, retention 7/30 ngày, tự hủy phiên sau 2 giờ).
- Python: truyền `seed`/`np.random.Generator` tường minh (`np.random.default_rng(seed)`, `torch.manual_seed`), không dùng trạng thái ngẫu nhiên toàn cục. Thời gian lấy qua tham số hoặc clock inject được.
- Interface chỉ ở ranh giới thật: client ML Service, provider LLM, kho artifact, clock.
- FastAPI: dùng `Depends` cho registry mô hình, cấu hình, client LLM để test thay thế được.

## 6. Dữ liệu và truy vấn

- Truy vấn tham số hóa (JPA/JDBC). Không ghép chuỗi SQL từ đầu vào người dùng. Sắp xếp chỉ theo danh sách cột cho phép (FLT, Bảng 7).
- Không trả entity JPA ra ngoài tầng ứng dụng; trả record DTO.
- Mọi ghi nhiều bảng (nạp artifact, cập nhật cảnh báo) trong một giao dịch.
- Không bao giờ trả bí mật, `password_hash`, khóa API trong response, log, CSV.
- Thời gian lưu `timestamptz` UTC; API trả ISO 8601 UTC; frontend hiển thị UTC+07:00 có tooltip UTC.

## 7. Định dạng và tổ chức file

- Java: một class public một file; thứ tự hằng số → trường → constructor → public → private; Spotless (google-java-format) + Checkstyle.
- Python: ruff (lint + format); import tuyệt đối từ gói `pipeline`, `ml_service`; một module một trách nhiệm.
- TypeScript: ESLint (+ Prettier nếu nhóm thống nhất); một component một file; hook bắt đầu bằng `use`.
- Import tường minh, xóa import/biến không dùng. Không tranh luận định dạng trong review — formatter quyết.

## 8. Độ phức tạp

- Cyclomatic complexity mỗi hàm < 10.
- `switch` theo enum được phép nếu đủ nhánh (switch expression Java, `match` Python, exhaustive check TS). Cùng một `switch` lặp ở nhiều nơi là dấu hiệu cần đa hình (xem file 02).

## 9. Dấu hiệu code có mùi cần dừng lại

| Mùi | Hành động |
|---|---|
| Hàm > 30 dòng | Tách theo mức trừu tượng |
| Class/module > 300 dòng | Tìm trách nhiệm thứ hai và tách |
| Cùng khối code lần thứ ba | Rút ra hàm/class dùng chung |
| Cùng công thức nghiệp vụ ở hai nơi | Gom ngay (xem file 03 "Một nơi cho mỗi tri thức") |
| Tên cần comment để hiểu | Đổi tên |
| Test khó viết | Tách I/O khỏi tính toán, inject clock/seed |
| Controller hoặc component có `if` nghiệp vụ | Chuyển xuống service/domain hoặc hàm thuần |
| Con số SRS viết thẳng trong logic | Đưa thành hằng số/cấu hình có tên |
