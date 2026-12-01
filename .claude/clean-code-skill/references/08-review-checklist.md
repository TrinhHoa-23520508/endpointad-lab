# 08. Review checklist before reporting completion

Self-review each item. Fix anything that fails before reporting done. For code on the mandatory cross-review list of MAN-SYS-006 (`split`, `calibrate`, `ensemble`, `evaluate`, `SecurityConfig`, `AlertStateMachine`, `ReplayService`), state in the report that a human review is needed and give the related FR ID.

## Traceability and scope

- [ ] The change is tied to specific FR/NFR/BR/DR IDs; nothing outside the SRS (H.4 Out of scope).
- [ ] Behaviour matches the FR's mandatory statement, exceptions and acceptance criteria; numbers taken exactly from the SRS.
- [ ] No dependency on an unclosed TBD without the assumption recorded in `PRODUCT_STATUS.md`.
- [ ] No MAN steps done on a human's behalf (accepting licenses, creating keys, sign-offs, closing TBDs, freezing results).
- [ ] Contracts (DR-01/02/03, OpenAPI, STOMP) not changed silently; any change went through Appendix I.3 and updated the docs.

## Result and data integrity

- [ ] No forbidden fields in features (BR-03); calibrate/ensemble never read test (BR-04); splits do not overlap (BR-05); injected data only in test (BR-06).
- [ ] Replay only uses the test split (BR-07); dashboard numbers come from the artifact, never edited by hand (BR-08).
- [ ] N/A with a reason, never replaced by 0 (BR-14).
- [ ] Explicit seeds; reruns give the same results.
- [ ] No raw data, artifacts or `.env` in the change (BR-02, NFR-DAT-001).

## Security

- [ ] Every new endpoint has a server-side role check per Table 72 and a permission test.
- [ ] Inputs checked for size/type/domain per Table 7; parameterized queries; CSV exports escape injection.
- [ ] No secrets in the frontend, logs, responses, artifacts or exported files (BR-13).
- [ ] No HTML rendered from log data.
- [ ] Operations that need auditing (section 4.10) write an `AuditLog`.

## Clean code

- [ ] Names use SRS terminology, units in names.
- [ ] Short functions doing one thing, ≤ 3 parameters, no boolean flag branching.
- [ ] No magic numbers; SRS thresholds are named constants/config in one place.
- [ ] Business knowledge lives in one place only (file 03).
- [ ] No business logic in controllers/components/route handlers.
- [ ] Errors use the right SRS codes in Problem Details format; no swallowed errors.
- [ ] Time via `Clock`/parameters; randomness via seeds.
- [ ] Any pattern used answers the three questions in file 02.

## Comments

- [ ] No comments restating code, no dead code, history or banners.
- [ ] Remaining comments state "why" or reference a correct requirement ID.
- [ ] TODOs (if any) have a tracking ID and are recorded in `PRODUCT_STATUS.md`.

## Tests

- [ ] The FR acceptance criterion has a test; boundary and error tests added.
- [ ] Idempotent operations tested by sending twice; state machines tested for forbidden edges.
- [ ] DB tests use Testcontainers PostgreSQL 16, no mocked repositories.
- [ ] No `sleep`, no order dependence, no real external services (Kaggle, LLM).
- [ ] All tests green; linters clean; `make check` green if available; coverage not lower.
- [ ] `local-docs/TESTING.md` updated with the Test Case IDs written.

## Documentation

- [ ] `local-docs/PRODUCT_STATUS.md` updated: FR status, next steps, risks, assumptions.
- [ ] `FRONTEND_BACKEND_MAPPING.md` / `SETUP.md` / `RUNBOOK.md` updated if endpoints, environment variables or commands changed (in English).

## Git

- [ ] Commit/push only when the user asked; no `Co-Authored-By` (AI) trailers, no "Generated with Claude Code" lines.

## Final report

State briefly: which FRs were delivered (fully/partly), tests added and their results, assumptions used, open items and blocking MAN steps (if any). Do not retell every step.
