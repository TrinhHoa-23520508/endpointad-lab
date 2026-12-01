# 02. Design pattern: dùng đúng chỗ

## Nguyên tắc chọn pattern

Pattern là phản ứng với một áp lực thiết kế cụ thể. Trước khi áp dụng, trả lời ba câu:

1. Vấn đề cụ thể là gì (nhiều nhánh theo loại, trạng thái có quy tắc chuyển, nguồn thay thế được, dự phòng khi lỗi)?
2. Cách đơn giản nhất không dùng pattern sai ở đâu?
3. Test nào chứng minh pattern làm việc thay đổi dễ hơn?

Không trả lời được cả ba thì không dùng.

## Pattern đã chốt cho dự án

| Pattern | Nơi dùng | Căn cứ SRS | Khi nào không |
|---|---|---|---|
| State (enum + bảng chuyển) | `Alert`, `UploadJob`, `ReplaySession` | Mục 3.16 | Cờ hai trạng thái đơn giản |
| Strategy / Registry | Detector trong pipeline (`iforest`, `pca`, `rf`, `xgb`, `deeplog`, `lstm_sup`); scorer trong ML Service theo `model_registry.json` | FR-MDL-002/003, NFR-MNT-001 | Chỉ một biến thể, không kế hoạch thêm |
| Chain of responsibility (ưu tiên nguồn) | Ánh xạ ATT&CK: nhãn cấy HIGH → nhãn gốc LMD MEDIUM → luật đã duyệt LOW → UNKNOWN | FR-XAI-002 | – |
| Fallback (strategy có thứ tự) | Nguồn điểm: ML Service `ONLINE` → điểm tính sẵn `PRECOMPUTED` → `UNSCORED` + thử lại 1 lần sau 5 giây | FR-ING-004, NFR-REL-001 | – |
| Adapter | Provider LLM `gemini` / `groq` / `openrouter` chọn bằng `LLM_PROVIDER`, có `LLM_FALLBACK_PROVIDER` | FR-XAI-003, A4, TBD-02 | – |
| Pipeline step (command) | Mỗi bước CLI (`ingest`, `normalize`, `window`, `split`, `dedup`, `inject`, `leakage-check`, `datasheet`, `features`, `train`, `calibrate`, `ensemble`, `evaluate`, `ablation`, `explain`, `attack-map`, `llm-precompute`, `export`) là một hàm có đầu vào/đầu ra tệp rõ | Mục 3.2–3.4 | – |
| Repository | Spring Data JPA trong `api` | – | Tính toán thuần |
| Application event + publisher có giới hạn tần suất | Đẩy `/topic/events` (≤ 4 lần/giây), `/topic/alerts`, `/topic/replay/{id}`, `/topic/uploads/{id}` | FR-ING-006 | Gọi đồng bộ trong cùng service |
| Worker hàng đợi đơn | Xử lý `UploadJob` (tối đa 1 job RUNNING), nạp artifact | FR-UPL-002, FR-ING-001 | – |

Pattern khác (Builder, Factory, Decorator...) chỉ thêm khi gặp áp lực rõ và ghi lý do trong mô tả PR, không ghi vào comment.

## State: Alert làm mẫu

Bảng chuyển nằm trong miền, service chỉ gọi hành vi. Yêu cầu chuyển tới đúng trạng thái hiện tại là idempotent (NFR-REL-002); chuyển không có trong bảng bị từ chối, không ghi dữ liệu.

```java
public enum AlertStatus {
    NEW, ACKNOWLEDGED, RESOLVED, FALSE_POSITIVE;

    private static final Map<AlertStatus, Set<AlertStatus>> ALLOWED = Map.of(
            NEW, EnumSet.of(ACKNOWLEDGED, RESOLVED, FALSE_POSITIVE),
            ACKNOWLEDGED, EnumSet.of(RESOLVED, FALSE_POSITIVE),
            RESOLVED, EnumSet.noneOf(AlertStatus.class),
            FALSE_POSITIVE, EnumSet.noneOf(AlertStatus.class));

    public boolean isTerminal() {
        return ALLOWED.get(this).isEmpty();
    }

    public boolean canTransitionTo(AlertStatus target) {
        return ALLOWED.get(this).contains(target);
    }
}
```

```java
public StatusChange changeStatus(AlertStatus target, Note note) {
    if (status == target) {
        return StatusChange.unchanged(id, status);
    }
    if (!status.canTransitionTo(target)) {
        throw new AlertInvalidStateException(id, status, target);
    }
    if (target == AlertStatus.FALSE_POSITIVE && note.isBlank()) {
        throw new InputInvalidException("note", "required for FALSE_POSITIVE");
    }
    AlertStatus previous = status;
    status = target;
    return StatusChange.of(id, previous, target, note);
}
```

`StatusChange` được application service dùng để ghi `AuditLog` và phát `/topic/alerts` trong cùng giao dịch/sau commit.

Tương tự cho `UploadJobState` (VALIDATING → QUEUED/REJECTED → RUNNING → COMPLETED/FAILED; xóa khi không RUNNING) và `ReplayState` (READY → PLAYING ⇄ PAUSED → FINISHED/STOPPED). Bảng đầy đủ ở `local-docs/SRS_DIGEST.md` §6.

Test bắt buộc: `@ParameterizedTest` bảng (từ, lệnh, kết quả) phủ mọi cạnh hợp lệ, mọi lệnh từ trạng thái cuối bị từ chối, lệnh lặp idempotent.

## Strategy / Registry: detector trong pipeline

Thêm mô hình mới chỉ cần thêm một lớp và đăng ký bằng `model_id` trong cấu hình; nơi dùng không đổi (NFR-MNT-001).

```python
class Detector(Protocol):
    model_id: str
    family: Family

    def is_applicable(self, train: TrainingSet) -> Applicability: ...
    def fit(self, train: TrainingSet, rng: np.random.Generator) -> None: ...
    def score(self, batch: FeatureBatch) -> np.ndarray: ...


DETECTORS: Mapping[str, Callable[[ModelConfig], Detector]] = {
    "iforest": IsolationForestDetector,
    "pca": PcaReconstructionDetector,
    "rf": RandomForestDetector,
    "xgb": XGBoostDetector,
    "deeplog": DeepLogDetector,
    "lstm_sup": SupervisedLstmDetector,
}
```

`is_applicable` trả về `Applicability.not_applicable("NO_POSITIVE_IN_TRAIN")` cho mô hình có giám sát trên T2; vòng lặp ghi N/A và tiếp tục mô hình khác.

Ở ML Service, scorer được dựng từ `model_registry.json` của artifact hoạt động; frontend đọc danh sách mô hình qua `GET /api/v1/models`.

## Fallback: nguồn điểm trực tuyến

```java
public ScoredBatch score(Track track, List<Event> events) {
    try {
        return mlServiceClient.predict(track, events, PREDICT_TIMEOUT);
    } catch (MlServiceUnavailableException timeoutOrError) {
        return precomputedScores.lookup(events)
                .withRemainingMarked(ScoreStatus.UNSCORED);
    }
}
```

Sự kiện `UNSCORED` được lên lịch thử lại đúng một lần sau 5 giây (qua scheduler + `Clock`, không `Thread.sleep`). Không tạo cảnh báo cho `UNSCORED`.

## Chain: ánh xạ ATT&CK theo ưu tiên nguồn

Mỗi nguồn là một hàm/lớp nhỏ trả 0..n `AttackCandidate`; bộ ánh xạ ghép theo thứ tự ưu tiên, giữ tối đa 3 ứng viên, loại technique không có trong `configs/attack_catalog.json` (ghi cảnh báo). Luật heuristic đọc từ `configs/attack_rules.yaml` đã được người duyệt (MAN-REV-002), không viết cứng trong code.

## Adapter: provider LLM

```python
class LlmProvider(Protocol):
    name: str
    def generate(self, prompt: Prompt, timeout_s: float) -> LlmRawResponse: ...
```

Một lớp cho mỗi provider; lựa chọn từ biến môi trường. Lớp `ExplanationService` (không phụ thuộc provider) chịu trách nhiệm: dựng prompt có `prompt_version`, chỉ gửi trường đã ẩn danh, kiểm JSON schema đầu ra, tính faithfulness, cache theo `(alert_id, prompt_version, llm_model)`. Tên mô hình lấy từ `LLM_MODEL`, không viết cứng (tên mô hình thay đổi thường xuyên).

## Repository (api)

- Spring Data `JpaRepository` trong tầng infrastructure/persistence; phương thức theo nghĩa nghiệp vụ (`findOpenAlertForHostWithin(hostId, since)`), không chuỗi `findByAAndBAndC` dài.
- Truy vấn tổng hợp cho dashboard (overview, timeline, heatmap) dùng truy vấn native/JPQL có tham số và index phù hợp; test với PostgreSQL thật.

## Dấu hiệu dùng pattern quá tay

- Interface đúng một cài đặt và không ở ranh giới (ML client, LLM provider, clock, kho artifact).
- Factory chỉ gọi `new` một lớp.
- Lớp `AbstractBase*`, hậu tố `Impl` không lý do.
- Hơn ba tầng gián tiếp cho một việc đơn giản (ví dụ tính precision).

Gặp các dấu hiệu này khi review: đơn giản hóa về code trực tiếp, giữ test để chứng minh hành vi không đổi.
