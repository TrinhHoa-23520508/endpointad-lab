# Workflow for building one feature (for AI sessions and team members)

This file describes **how** to work; the **coding rules** are in `.claude/clean-code-skill/SKILL.md`; the **requirements** are in `SRS_DIGEST.md`; **where things stand** is in `PRODUCT_STATUS.md`.

## 1. Start of session (5 minutes)

1. Read `PRODUCT_STATUS.md`: the latest session log, FRs marked 🟨/⛔, closed TBDs, next steps, change proposals awaiting approval.
2. Check that the actual repo matches the recorded state (folders, are tests green: `make check` or each component's tests). Mismatch → fix `PRODUCT_STATUS.md` first.
3. Load the skill: read `.claude/clean-code-skill/SKILL.md` (if Claude Code has not activated it automatically).
4. Decide the session's work: per the user's request; if none, take the "Next steps" item (High priority in the current phase).

If the needed information is a human decision (TBD, schedule, scope) and is not in the docs: ask the user briefly **once**, and meanwhile do the parts that do not depend on it.

## 2. Building one FR – step by step

| Step | Work | Output |
|---|---|---|
| 1. Understand | Read the FR in `SRS_DIGEST.md` (statement, exceptions, acceptance criteria, related BRs); open the SRS PDF at the right page if the exact wording is needed | List of behaviours + numbers that must be exact |
| 2. Dependencies | Check prerequisite TBD/MAN/FRs; related contracts (DR-01/02/03, OpenAPI) | Assumptions recorded in `PRODUCT_STATUS.md` if any |
| 3. Small design | Choose component, package, names using SRS terminology; look for things to reuse (skill ref 03) | – |
| 4. Tests first | Write tests for acceptance criteria + edges + errors (`TESTING.md` §4) | Red tests |
| 5. Implement | Minimal code to go green; named SRS constants; correct error codes | Green tests |
| 6. Refactor | Names, extract functions, remove duplication; no unnecessary patterns | Tests still green |
| 7. Verify | Linter + component tests + integrity tests (for the pipeline) + `make check` if available | Run results |
| 8. Review | `references/08-review-checklist.md` | Fix failing items |
| 9. Documentation | `PRODUCT_STATUS.md` (FR ✅/🟨, test IDs, log), `TESTING.md` (Test Case ID), `FRONTEND_BACKEND_MAPPING.md` / `SETUP.md` / `RUNBOOK.md` if changed | Docs match the code |
| 10. Report | FR delivered, tests + results, assumptions, open items, blocking MAN steps | Short message |

An FR may take several sessions; mark it 🟨 and state clearly what is and is not done.

## 3. AI ↔ human boundary

AI **can**: write code, tests, scripts, sample configs, `.env.example` (placeholders), a draft `openapi.yaml`, draft `configs/attack_rules.yaml`/`evtx_technique_map.csv` (marked "not reviewed"), draft documents, and run the pipeline on data the user has already downloaded when asked.

AI **does not** (MAN steps – Planning chapter 3, reasons L1–L5):

| Type | Examples | Step |
|---|---|---|
| Legal / licenses | Accept Kaggle terms, read and decide on the LMD-2023 license, GPL-3.0 | MAN-DATA-001..004 |
| Identity / secrets | Create accounts, API tokens, LLM keys; generate and write real `.env` values; revoke keys | MAN-ACC-002..004 |
| Expert judgement | Sign off schema/ATT&CK mappings (`reviewed_by`), fix the T3 list, decide the PASS/WARN/FAIL leakage verdict, approve splits, check "too good" results, review LLM explanations | MAN-REV-*, MAN-EXP-003/004 |
| Decisions | Close any TBD; change scope; approve SRS changes | Appendix F, I.3 |
| Freezing | Create the `results-v1` tag, edit/overwrite frozen numbers | MAN-EXP-006 |
| Person-to-person / final | Sign the API contract, UX review, clean-machine run, final secrets sweep, demo with the instructor, submission | MAN-SYS-*, MAN-ADV-*, MAN-DOC-* |

When blocked by a MAN step: name the step ID, continue with synthetic fixtures/marked default configs, and record ⛔ or the assumption in `PRODUCT_STATUS.md`.

AI commits/pushes/creates PRs only when the user asks, and never adds AI co-author trailers.

## 4. When the SRS is unclear or needs changing

1. Never change behaviour/contracts silently.
2. Record it in `PRODUCT_STATUS.md` §9 using the template:

```
| # | Issue (requirement ID, SRS page) | Proposal + impact (UC, contract, tests, artifact) | Awaiting decision |
```

3. If work must continue: choose the lowest-risk option, isolate it behind config/constants so it is easy to change, and mark it clearly as an assumption.
4. When the team lead approves: update `SRS_DIGEST.md` + note that the SRS PDF needs editing (Version history) – editing the PDF is a human task (MAN-ADV-003).

## 5. End of session (mandatory)

Update `PRODUCT_STATUS.md`:

- FR/NFR tables: status + Tests.
- Section 7 "Next steps": the next 1–3 concrete tasks.
- Section 8 "Risks", section 10 "Technical decisions" if any.
- Add one row at the top of the "Session log":

```
| YYYY-MM-DD | <AI/name> | <what was done, short> | <FR-...> | <open / blocked by MAN-...> |
```

## 6. End-of-task report template

```
Done: FR-ING-005 (complete) – group alerts by host + severity classification.
Tests: TC-ING-005-01..06 (api/src/test/.../AlertGrouperTest, SeverityClassifierTest) – green; ./mvnw verify green.
Assumptions: default severity boundaries 0.25/0.5/0.75 (TBD-05 not closed).
Open: publishing /topic/alerts (FR-ING-006) not wired yet.
Needs a human: cross-review of AlertStateMachine (MAN-SYS-006).
```

## 7. Priorities when time is short

1. High demo flow: import artifact → Overview/Alerts/details → replay + attack injection + fallback → Model comparison.
2. Result integrity (BR-03..06) and security (NFR-SEC) – mandatory acceptance conditions.
3. Cheap Medium items with demo value (alert triage, CSV, Benchmark, heatmap, Settings) to reach ≥ 16/20.
4. Low (FR-SET-002) only after G4.

Fallbacks accepted by the SRS/Planning: use precomputed scores when ML is slow; 1 seed (`n_seeds=1`) when time runs out for sequence training; drop a failing model from the ensemble; disable the LLM and keep SHAP; the frontend reads static JSON if the API is late (R6). Every fallback must be recorded in `PRODUCT_STATUS.md` and the report.
