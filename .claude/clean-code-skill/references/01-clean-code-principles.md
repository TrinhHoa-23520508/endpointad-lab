# 01. Clean code principles

All examples come from the EndpointAD Lab domain so they apply directly. They apply to Java (api), Python (pipeline, ml-service, tools) and TypeScript (web).

## 1. Naming

- A name answers "what is this / what does it do" without reading the body.
- Use exact SRS terms, consistently across components:

| SRS concept | Name in code | Do not use |
|---|---|---|
| Normalized event `endpoint_event` | `Event`, `EndpointEvent` | `Log`, `Record`, `Entry` |
| Alert | `Alert` | `Incident`, `Detection`, `Finding` |
| One model's score for one event | `Prediction` | `Result`, `Score` (as a class name) |
| Versioned results folder | `Artifact`, `ArtifactImport`, `runId` | `Bundle`, `Package` |
| List of available models | `ModelRegistry`, `modelId` | `ModelList` |
| Replay session | `ReplaySession` | `Playback`, `Simulation` |
| Upload job | `UploadJob` | `Task`, `ImportJob` |
| Candidate technique | `AttackCandidate` | `Tag`, `Label` |
| Data branch | `track` = `W` / `L` | `os`, `branch` |
| Scenario | `scenario` = `T1`/`T2`/`T3`/`LIVE`/`UPLOAD-<jobId>` | `dataset`, `mode` |
| Threshold | `tau`, `tauEns` (Java/TS), `tau`, `tau_ens` (Python) | `cutoff`, `limit` |
| Severity margin | `margin` (m) | `ratio` |
| Score source | `scoreSource` ∈ `ONLINE`, `PRECOMPUTED`; `scoreStatus` ∈ `SCORED`, `PENDING`, `UNSCORED` | `fromCache` |

- Keep the data-contract field names (`event_uid`, `host_id`, `os_family`, `log_channel`, `event_code`, `label_source`, `split`...) in the storage/JSON layer; map to camelCase in Java/TS in one place (DTO/mapper) without changing meaning.
- Units in names when ambiguous: `predictTimeoutMs`, `explainTimeoutSeconds`, `groupingWindowSeconds`, `maxBatchBytes`, `maxUploadRows`, `windowSize`, `windowStep`.
- Booleans start with `is/has/can`: `isAnomaly`, `isShort`, `dupInTrain`/`is_dup_in_train`, `hasLeakageFlag`. Avoid double negatives.
- Do not use generic `Manager`, `Helper`, `Util`, `Data`, `Info`, `Processor` as class/module names.

Wrong and right:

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

## 2. Functions and methods

- One level of abstraction per function. Orchestrators (e.g. `run_build(config)`) only call steps; detail functions do not mix I/O with computation.
- Target length < 20 lines; > 30 lines must be split.
- At most 3 parameters. 4 or more → group into a `record` (Java), `@dataclass(frozen=True)` (Python), object type (TS).
- No boolean parameters that switch behaviour: split into `trainClassic()` / `trainSequence()` instead of `train(isSequence)`.
- Early return; at most 2 levels of nesting.
- A function either changes state or returns a value.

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

The escalation rule (at least HIGH when there is a HIGH-confidence technique in Credential Access or Lateral Movement – FR-ING-005) is a separate named function, not another branch in the function above.

## 3. Types

- Immutable value objects for small constrained concepts: `SeverityBoundaries(b1, b2, b3)` checks `0 < b1 < b2 < b3 < 1` in its constructor; `GroupingWindow(seconds)` checks 10–600; `ReplaySpeed` ∈ {1, 10, 50, 100}; `Seed` ∈ {13, 42, 2026}.
- Enums for closed domains: `Severity`, `AlertStatus`, `UploadJobState`, `ReplayState`, `ScoreSource`, `Confidence` (HIGH/MEDIUM/LOW/UNKNOWN), `Track`, `ThresholdPolicy` (P1/P2), `LeakageVerdict` (PASS/WARN/FAIL).
- No primitive obsession: do not pass `String status` or `int speed` everywhere.
- Constructors guarantee the object is valid at creation.
- Python: `@dataclass(frozen=True)` or Pydantic models (FastAPI) for config and DTOs; full type hints; no untyped `dict` across modules.
- TypeScript: `strict: true`; types generated from OpenAPI; literal unions for enums (`type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL'`); no `any`.

## 4. Error handling

- Use the exact SRS section 3.18 error codes (see `local-docs/SRS_DIGEST.md` §8). Do not invent new codes when the SRS has one; if a new code is needed, propose a change per Appendix I.3.
- Java: business exceptions carry a code (`AlertInvalidStateException` → `ALERT_INVALID_STATE` 409). Map to Problem Details (RFC 9457) in **one** `@RestControllerAdvice`. Format: `{ "code", "status", "message", "details": [{field, reason}], "traceId" }`.
- 401 for missing/invalid authentication, 403 `ACCESS_DENIED` (audited, no data change), 404 `NOT_FOUND`.
- Python pipeline: exceptions with a code (`PipelineError(code="DATA_SOURCE_MISSING", ...)`); the CLI prints how to fix it and exits non-zero. **Never overwrite the old benchmark/artifact on error**: write to a temporary folder, then rename atomically when done.
- Per-record errors (ingest, upload) never break other valid records: collect them into `rejected[]` / per-row error reports.
- Never catch a broad `Exception` and ignore it. If you catch, log with context (traceId) and rethrow or convert.
- Data states (N/A, TIMEOUT, UNSCORED) are not API errors: represent them with a status field + reason.

## 5. Dependencies, time, randomness

- Java: constructor injection, `final` fields, no field injection. Inject `Clock` into all time logic (60-second alert grouping, 5-minute login lock, token expiry, 7/30-day retention, auto-removal of sessions after 2 hours).
- Python: pass `seed`/`np.random.Generator` explicitly (`np.random.default_rng(seed)`, `torch.manual_seed`), no global random state. Time comes from parameters or an injectable clock.
- Interfaces only at real boundaries: ML Service client, LLM provider, artifact store, clock.
- FastAPI: use `Depends` for the model registry, config and LLM client so tests can substitute them.

## 6. Data and queries

- Parameterized queries (JDBC). Never build SQL strings from user input. Sort only by an allow-list of columns (FLT, Table 7).
- Never return persistence entities outside the application layer; return record DTOs.
- Every multi-table write (artifact import, alert update) in one transaction.
- Never return secrets, `password_hash` or API keys in responses, logs or CSV.
- Times stored as `timestamptz` UTC; the API returns ISO 8601 UTC; the frontend shows UTC+07:00 with a UTC tooltip.

## 7. Formatting and file organization

- Java: one public class per file; order constants → fields → constructor → public → private; Spotless (google-java-format) + Checkstyle.
- Python: ruff (lint + format); absolute imports from the `pipeline`, `ml_service` packages; one responsibility per module.
- TypeScript: ESLint (+ Prettier if the team agrees); one component per file; hooks start with `use`.
- Explicit imports, remove unused imports/variables. No formatting debates in review — the formatter decides.

## 8. Complexity

- Cyclomatic complexity per function < 10.
- A `switch` over an enum is fine if exhaustive (Java switch expression, Python `match`, TS exhaustive check). The same `switch` repeated in several places signals the need for polymorphism (see file 02).

## 9. Code smells that mean stop

| Smell | Action |
|---|---|
| Function > 30 lines | Split by level of abstraction |
| Class/module > 300 lines | Find the second responsibility and split |
| Same block of code the third time | Extract a shared function/class |
| Same business formula in two places | Consolidate now (see file 03 "One place for each piece of knowledge") |
| A name that needs a comment to understand | Rename |
| Hard-to-write test | Separate I/O from computation, inject clock/seed |
| Business `if` in a controller or component | Move to service/domain or a pure function |
| SRS number written directly in logic | Make it a named constant/config |
