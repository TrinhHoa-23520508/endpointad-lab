# 02. Design patterns: use them in the right place

## Choosing a pattern

A pattern is a response to a specific design pressure. Before applying one, answer three questions:

1. What is the concrete problem (many branches by type, states with transition rules, replaceable sources, fallback on failure)?
2. Where does the simplest pattern-free approach go wrong?
3. Which test proves the pattern makes change easier?

If you cannot answer all three, do not use it.

## Patterns fixed for the project

| Pattern | Where | SRS basis | When not |
|---|---|---|---|
| State (enum + transition table) | `Alert`, `UploadJob`, `ReplaySession` | Section 3.16 | Simple two-state flags |
| Strategy / Registry | Pipeline detectors (`iforest`, `pca`, `rf`, `xgb`, `deeplog`, `lstm_sup`); ML Service scorers per `model_registry.json` | FR-MDL-002/003, NFR-MNT-001 | Only one variant and no plan to add more |
| Chain of responsibility (source priority) | ATT&CK mapping: injected label HIGH → original LMD label MEDIUM → reviewed rule LOW → UNKNOWN | FR-XAI-002 | – |
| Fallback (ordered strategy) | Score source: ML Service `ONLINE` → precomputed score `PRECOMPUTED` → `UNSCORED` + one retry after 5 seconds | FR-ING-004, NFR-REL-001 | – |
| Adapter | LLM providers `gemini` / `groq` / `openrouter` chosen by `LLM_PROVIDER`, with `LLM_FALLBACK_PROVIDER` | FR-XAI-003, A4, TBD-02 | – |
| Pipeline step (command) | Each CLI step (`ingest`, `normalize`, `window`, `split`, `dedup`, `inject`, `leakage-check`, `datasheet`, `features`, `train`, `calibrate`, `ensemble`, `evaluate`, `ablation`, `explain`, `attack-map`, `llm-precompute`, `export`) is a function with clear file inputs/outputs | Sections 3.2–3.4 | – |
| Repository | Data access in `api` (JdbcTemplate) | – | Pure computation |
| Application event + rate-limited publisher | Pushing `/topic/events` (≤ 4 times/second), `/topic/alerts`, `/topic/replay/{id}`, `/topic/uploads/{id}` | FR-ING-006 | Synchronous calls within one service |
| Single-queue worker | Processing `UploadJob` (at most 1 RUNNING job), artifact import | FR-UPL-002, FR-ING-001 | – |

Other patterns (Builder, Factory, Decorator...) are only added under clear pressure, with the reason stated in the PR description, not in a comment.

## State: Alert as the example

The transition table lives in the domain; the service only calls behaviour. A request to transition into the current state is idempotent (NFR-REL-002); transitions not in the table are rejected without writing data.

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

The application service uses `StatusChange` to write the `AuditLog` and publish `/topic/alerts` in the same transaction/after commit.

The same applies to `UploadJobState` (VALIDATING → QUEUED/REJECTED → RUNNING → COMPLETED/FAILED; deletable when not RUNNING) and `ReplayState` (READY → PLAYING ⇄ PAUSED → FINISHED/STOPPED). Full tables in `local-docs/SRS_DIGEST.md` §6.

Mandatory tests: a `@ParameterizedTest` table (from, command, result) covering every valid edge, every command from a terminal state rejected, repeated commands idempotent.

## Strategy / Registry: pipeline detectors

Adding a new model only requires adding a class and registering it by `model_id` in the config; call sites do not change (NFR-MNT-001).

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

`is_applicable` returns `Applicability.not_applicable("NO_POSITIVE_IN_TRAIN")` for supervised models on T2; the loop records N/A and continues with the other models.

In the ML Service, scorers are built from the active artifact's `model_registry.json`; the frontend reads the model list via `GET /api/v1/models`.

## Fallback: online score source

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

`UNSCORED` events are scheduled for exactly one retry after 5 seconds (via a scheduler + `Clock`, not `Thread.sleep`). No alerts are created for `UNSCORED`.

## Chain: ATT&CK mapping by source priority

Each source is a small function/class returning 0..n `AttackCandidate`s; the mapper combines them in priority order, keeps at most 3 candidates, and drops techniques not in the attack catalog (with a warning). Heuristic rules are read from `configs/attack_rules.yaml` reviewed by a human (MAN-REV-002), never hard-coded.

## Adapter: LLM providers

```python
class LlmProvider(Protocol):
    name: str
    def generate(self, prompt: Prompt, timeout_s: float) -> LlmRawResponse: ...
```

One class per provider; chosen from environment variables. A provider-independent `ExplanationService` is responsible for: building the prompt with a `prompt_version`, sending only anonymized fields, validating the output JSON schema, computing faithfulness, caching by `(alert_id, prompt_version, llm_model)`. The model name comes from `LLM_MODEL`, never hard-coded (model names change often).

## Repository (api)

- Data access in the infrastructure/persistence layer; methods named by business meaning (`findOpenAlertForHostWithin(hostId, since)`), not long `findByAAndBAndC` chains.
- Aggregate queries for the dashboard (overview, timeline, heatmap) use parameterized SQL with suitable indexes; tested against a real PostgreSQL.

## Signs of pattern overuse

- An interface with exactly one implementation that is not at a boundary (ML client, LLM provider, clock, artifact store).
- A factory that only calls `new` on one class.
- `AbstractBase*` classes, `Impl` suffixes without a reason.
- More than three levels of indirection for a simple task (e.g. computing precision).

When you see these in review: simplify to direct code, and keep the tests to prove behaviour is unchanged.
