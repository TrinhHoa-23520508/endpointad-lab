# 04. Comments policy

## Principle

Code must explain itself through names and structure. Comments are the last resort, and every comment must answer "**Why** does this code exist, or why can it not be done differently?", not "What does this code do?". Applies equally to Java, Python, TypeScript, SQL migrations and YAML config.

## Allowed (rare)

| Type | Example |
|---|---|
| Reference to the source of a decision | `// BR-04: T3 reuses T1's tau, the threshold is not re-chosen` ; `# FR-DAT-007: switch to time_blocks when a split has < 1% positives` |
| Non-obvious reason | Why a counter-intuitive approach was chosen, with the external constraint (library limit, Colab behaviour, LLM quota) |
| Consequence warning | Mandatory ordering (fit on train only before transforming val/test) |
| Math formula | One line stating the formula when a vectorized implementation hides it: `# m = (s - tau_ens) / (1 - tau_ens)` |
| Public API docs | Javadoc for boundary interfaces (`MlServiceClient`), docstrings for public functions of a Python package called by other components, OpenAPI descriptions for endpoints. Short: purpose, preconditions, errors raised |
| License/citation notes | At the top of data-processing files with license conditions (e.g. GPL-3.0 of EVTX-ATTACK-SAMPLES) |

Requirement IDs in comments must be IDs that exist in the SRS. Never use a comment instead of a test for an acceptance criterion.

## Forbidden

- Restating the line of code (`// increment i`, `# loop over rows`).
- Commented-out code. Delete it, Git remembers.
- History, author, edit-date comments. Use commit messages.
- Section banners (`// ===== GETTERS =====`, `# ---- helpers ----`).
- TODOs without a tracking ID. A valid TODO: `TODO(FR-UPL-003)` or `TODO(#12)`, and it must be recorded in `local-docs/PRODUCT_STATUS.md`. No TODOs in work reported as "done".
- Comments compensating for a bad name. Rename first.
- Javadoc/docstrings repeating the function name (`"""Gets the name."""`).
- Mandatory docstrings on every private function, getter or small component.
- Comments containing secrets, personal paths or raw data.

## Replacing comments with code

| Instead of | Do |
|---|---|
| A comment explaining a block | Extract the block into a descriptively named function |
| A comment explaining a condition | Assign it to a named variable/function (`is_short_window`, `hasHighConfidenceLateralMovement`) |
| A comment explaining a number | A named constant (`PREDICT_TIMEOUT = Duration.ofMillis(200)`) |
| A comment explaining behaviour | A test named after the behaviour |

```python
# if validation has enough positives maximize F1, otherwise use the 99th percentile
if (y_val == 1).sum() >= 30: ...
```

```python
if has_enough_validation_positives(y_val):
    return choose_tau_maximizing_f1(scores_val, y_val)
return choose_tau_at_quantile(scores_val, TARGET_FPR_QUANTILE)
```

## Test names are documentation

```java
@Test
void groupsAnomaliesOfSameHostWithin60SecondsIntoOneAlert() { ... }
```

```python
def test_calibrate_never_receives_test_split(): ...
```

```ts
it('shows N/A with a reason when a metric cannot be computed', ...)
```

Do not write `// given / when / then`; separate the three blocks with blank lines. Java may use `@DisplayName` when needed.

## Check before finishing

Go through every comment in the change; delete it if it is on the forbidden list. To keep it, it must fit one of the "Allowed" types. If you cannot state a reason, delete it.

Note: existing code comments and user-facing UI/error messages are in Vietnamese (the product's user language); new documentation is in English.
