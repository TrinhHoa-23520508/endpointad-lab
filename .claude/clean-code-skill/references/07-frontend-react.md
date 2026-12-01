# 07. Frontend: React 18 + TypeScript + Vite

Fixed stack (SRS 2.5): React 18, TypeScript, Vite, Tailwind CSS (shadcn/ui-style components), Apache ECharts. Supporting libraries chosen once and recorded in `local-docs/PRODUCT_STATUS.md` (technical decisions): React Router, TanStack Query, `@stomp/stompjs`, Vitest + React Testing Library + MSW.

## Pages (11 pages, section 5.1)

| Page | Path | FR |
|---|---|---|
| Login | `/login` | FR-AUT-001 |
| Overview | `/` | FR-OVR-001..003 |
| Alerts (+ details drawer `?alertId=`) | `/alerts` | FR-ALT-001..004, FR-XAI-001..004 |
| Hosts | `/hosts`, `/hosts/:id` | FR-HST-001..002 |
| Model comparison | `/models` | FR-CMP-001..003 |
| ATT&CK | `/attack` | FR-ATK-001..002 |
| Replay | `/replay` | FR-RPL-001..003, FR-ING-006 |
| Upload | `/upload` | FR-UPL-001..003 |
| Benchmark | `/benchmark` | FR-BEN-001..002 |
| Admin | `/admin` | FR-AUT-004, FR-ING-001, FR-SET-001, audit |
| About | `/about` | SRS 2.6 |

Page → endpoint → topic mapping in `local-docs/FRONTEND_BACKEND_MAPPING.md`.

## Mandatory UI rules

- All UI text is in Vietnamese (the product's user language). Layout: left navigation bar; top bar with the scenario selector (T1/T2/T3/LIVE/UPLOAD-*), time range, real-time connection state, account.
- SOC-style dark theme by default; light/dark/system mode stored in the browser (FR-SET-002, Low). ECharts switches palettes with the mode.
- Severity always has **colour and text**: Critical (red), High (orange), Medium (yellow), Low (blue). One `SeverityBadge` component.
- Every page has **loading, empty (with guidance) and error** states. Values that cannot be computed show "N/A" with an explanation (BR-14) via the `NaValue` component; never show 0 instead of N/A.
- Times shown in Vietnam time (UTC+07:00) with a UTC tooltip. One formatting function in `lib/`.
- Filters are reflected in the URL (shareable); `alertId` in the URL reopens the drawer. An invalid filter → keep the previous filter and show a message.
- Hide buttons the user has no permission for, but **never** rely on hiding for protection (the server checks). On 401 → redirect to `/login`.
- Model list, scenarios and techniques come from the API; never hard-coded (NFR-MNT-001).
- Show the score source (`ONLINE`/`PRECOMPUTED`) and the `UNSCORED` state with an icon + tooltip; ML/LLM service status icons (NFR-REL-001).
- LLM explanations always sit next to the SHAP chart with the faithfulness badge; a "explanation may not be faithful" warning when faithfulness < 0.6 (BR-09).
- Techniques link to `https://attack.mitre.org/techniques/...`.
- Injected alerts show an "Injected attack" label; T3 shows a leakage flag when `leakage_flag=true`.

## Frontend security

- No secrets in code or the bundle: no LLM keys, no ingest token, no `JWT_SECRET` (NFR-SEC-002). Check: searching `web/dist/` for key strings = 0 results.
- The access token is kept in memory; the refresh token is an HttpOnly cookie set by the server.
- Never render HTML from log data (`raw_message`, `command_line`...): no `dangerouslySetInnerHTML`. The Markdown datasheet is rendered by a sanitizing library, no raw HTML.
- The frontend only calls `api` (through nginx's `/api`, `/ws` proxy); never the ML Service or the LLM.

## Real time

- STOMP over `/ws`, authenticated with the access token in the CONNECT frame. Channels: `/topic/events`, `/topic/alerts`, `/topic/replay/{sessionId}`, `/topic/uploads/{jobId}`.
- Disconnect: reconnect automatically with backoff 1–2–4–8 seconds (max 30 seconds), then reload the latest data via REST.
- Incremental updates of KPIs/charts; batch rendering (requestAnimationFrame or throttle) to keep ≥ 30 fps during 100× replay (NFR-PERF-003). The live event chart limits its number of points.

## Charts (ECharts)

- Timeline: buckets of 1 minute/5 minutes/1 hour/1 day so there are ≤ 500 points; brush/zoom updates the page's time filter; Critical moments marked.
- Host timeline: at most 5,000 points; sampling must keep every anomalous point.
- Model comparison: mean ± std table + `n_seeds`, best value per column in bold, N/A with a reason, P1/P2 policy stated; overlaid ROC/PR with per-model toggles, AUC in the legend; threshold slider 0.00–1.00 step 0.01 reading `confusion_grid` (no model calls), τ marker.
- ATT&CK heatmap: tactic columns in Enterprise Matrix order, log colour scale, legend with numbers; Detected/Missed mode: green (Recall ≥ 0.5), yellow (0 < Recall < 0.5), red (0).
- Displayed numbers must equal `metrics.json` rounded to 4 digits (NFR-DAT-002) – never recompute metrics in the frontend.

## Accessibility (NFR-USB-002)

- Contrast ≥ 4.5:1 in both modes; severity never conveyed by colour alone; every interactive element usable by keyboard (drawer, tables, slider).
- Usability target: from Overview to a Critical alert's details in ≤ 3 clicks.

## Code structure

- Components receive props and never call the API directly; data comes through hooks in feature folders (e.g. `useAlerts(filter)`).
- Components contain no business logic (no severity or metric computation); only display formatting.
- Types follow the API contract; no `any`; `strict: true`.
- One component per file; PascalCase names; hooks `useX`; UI constants (page sizes 20/50/100, speeds 1/10/50/100) in one place.
- Without the real API: run against mocks (`npm run dev:mock`, MSW).

## Tests

| Item | Tests | Tools |
|---|---|---|
| Data hooks | success, error, empty, filter parameters | Vitest + MSW |
| Shared components | `SeverityBadge` has text; `NaValue` shows the reason | RTL |
| Pages | loading/empty/error; filters ↔ URL; buttons hidden by role | RTL + MSW |
| STOMP client | backoff 1–2–4–8–…–30, REST reload after reconnect | Vitest fake timers |
| Demo flow | Overview → Critical details in ≤ 3 clicks | Playwright (recommended) |

Never retest server logic in the frontend. No full-page snapshot tests (brittle, low value).
