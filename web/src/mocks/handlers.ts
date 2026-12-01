import type { AlertStatus, AlertSummary, ReplaySession, Role, Track, UploadJob } from '@/api/types';
import { canTransitionAlert } from '@/lib/alertStateMachine';
import { parseAlertFilters } from '@/lib/alertFilters';
import { canReplay } from '@/lib/replayStateMachine';
import * as A from './analytics';
import { ABLATION, BENCH_STATS, DATASHEET, LEAKAGE } from './bench';
import { mockBus } from './bus';
import { ATTACK_LIBRARY, MODEL_REGISTRY } from './catalog';
import { addAudit, alertDetail, allAlerts, contextEvents, findAlert, HOSTS, RUN_ID, state, TRACK, uuid } from './db';

export interface MockRequest {
  method: string;
  path: string;
  query: URLSearchParams;
  body: unknown;
  headers: Headers;
}

export interface MockResponse {
  status: number;
  body?: unknown;
  headers?: Record<string, string>;
  raw?: BodyInit;
}

type Handler = (req: MockRequest, params: string[]) => MockResponse;

const BOM = String.fromCharCode(0xfeff);
const ok = (body: unknown, status = 200): MockResponse => ({ status, body });
const problem = (status: number, code: string, message = '', details: { field: string; reason: string }[] = []): MockResponse => ({
  status,
  body: { code, status, message, details, traceId: Math.random().toString(16).slice(2, 18) },
  headers: { 'Content-Type': 'application/problem+json' },
});

const SESSION_KEY = 'endpointad.mock.session';
const TOKEN_PREFIX = 'mock-token-';

function currentUser(req: MockRequest) {
  const auth = req.headers.get('Authorization') ?? '';
  const id = auth.startsWith(`Bearer ${TOKEN_PREFIX}`) ? auth.slice(`Bearer ${TOKEN_PREFIX}`.length) : null;
  return state.users.find((u) => u.id === id) ?? null;
}

const RANK: Record<Role, number> = { VIEWER: 1, ANALYST: 2, ADMIN: 3 };

function scopeOf(q: URLSearchParams): A.ScopeQ {
  const from = q.get('from');
  const to = q.get('to');
  return { scenario: q.get('scenario') || 'T1', from: from ? Date.parse(from) : null, to: to ? Date.parse(to) : null };
}

function paginate<T>(items: T[], q: URLSearchParams) {
  const page = Number(q.get('page') ?? 0);
  const size = Number(q.get('size') ?? 20);
  return {
    content: items.slice(page * size, page * size + size),
    page,
    size,
    totalElements: items.length,
    totalPages: Math.ceil(items.length / size),
  };
}

function loginResponse(user: (typeof state.users)[number]) {
  return { accessToken: `${TOKEN_PREFIX}${user.id}`, expiresIn: 3600, user: { id: user.id, username: user.username, role: user.role } };
}

function filterAlerts(q: URLSearchParams): AlertSummary[] | MockResponse {
  const f = parseAlertFilters(q);
  if ((q.get('q') ?? '').length > 200) return problem(400, 'INPUT_INVALID', '', [{ field: 'q', reason: 'max 200' }]);
  if (q.get('from') && q.get('to') && Date.parse(q.get('from')!) >= Date.parse(q.get('to')!)) {
    return problem(400, 'INPUT_INVALID', '', [{ field: 'from', reason: 'from phải trước to' }]);
  }
  const scope = scopeOf(q);
  let list = (state.alerts[f.scenario] ?? []).filter((a) => A.inScope(a, scope));
  if (f.host) list = list.filter((a) => a.hostId.includes(f.host));
  if (f.severity.length) list = list.filter((a) => f.severity.includes(a.severity));
  if (f.status.length) list = list.filter((a) => f.status.includes(a.status));
  if (f.technique) list = list.filter((a) => a.techniques.some((t) => t.techniqueId === f.technique));
  if (f.topModel) list = list.filter((a) => a.topModel === f.topModel);
  if (f.scoreSource) list = list.filter((a) => a.scoreSource === f.scoreSource);
  if (f.q) {
    const needle = f.q.toLowerCase();
    list = list.filter((a) => alertDetail(a).events.some((e) => `${e.process_name} ${e.command_line}`.toLowerCase().includes(needle)));
  }
  const dir = f.dir === 'asc' ? 1 : -1;
  return [...list].sort((a, b) => dir * (f.sort === 'maxScore' ? a.maxScore - b.maxScore : Date.parse(a.lastTs) - Date.parse(b.lastTs)));
}

const eventIndex = new Map<string, AlertSummary>();

function setAlertStatus(a: AlertSummary, to: AlertStatus, note: string | undefined, actor: string): MockResponse | null {
  if (a.status === to) return null;
  if (!canTransitionAlert(a.status, to)) return problem(409, 'ALERT_INVALID_STATE');
  if (to === 'FALSE_POSITIVE' && !note) return problem(400, 'INPUT_INVALID', '', [{ field: 'note', reason: 'required' }]);
  const hist = state.history.get(a.id) ?? [];
  hist.push({ ts: new Date().toISOString(), actor, from: a.status, to, note: note ?? null });
  state.history.set(a.id, hist);
  addAudit(actor, 'ALERT_STATUS', `alert:${a.id}`, { status: a.status }, { status: to });
  a.status = to;
  if (note) a.note = note;
  mockBus.publish('/topic/alerts', { type: 'UPDATED', alert: a });
  return null;
}

function csvCell(v: unknown): string {
  let s = v == null ? '' : String(v);
  if (/^[=+\-@]/.test(s)) s = `'${s}`;
  return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

function replayPatch(id: string, cmd: string, user: string, fn: (s: ReplaySession) => MockResponse | void): MockResponse {
  const s = state.replays.find((x) => x.id === id);
  if (!s) return problem(404, 'NOT_FOUND');
  const command = cmd as Parameters<typeof canReplay>[1];
  if (!canReplay(s.state, command, command === 'inject' ? 'W' : s.track)) return problem(409, 'REPLAY_INVALID_STATE');
  if (command === 'inject' && s.track !== 'W') return problem(422, 'REPLAY_INJECT_UNSUPPORTED');
  const res = fn(s);
  if (res) return res;
  addAudit(user, `REPLAY_${cmd.toUpperCase()}`, `replay:${id}`);
  mockBus.publish(`/topic/replay/${id}`, { session: s, latencyMs: 12, missedInjected: [] });
  return ok(s);
}

const routes: [string, RegExp, Handler, Role | null][] = [
  [
    'POST',
    /^\/auth\/login$/,
    (req) => {
      const { username, password } = (req.body ?? {}) as { username?: string; password?: string };
      const user = state.users.find((u) => u.username === username);
      if (!user || !password) return problem(401, 'AUTH_INVALID_CREDENTIALS');
      if (user.locked) return problem(423, 'AUTH_LOCKED');
      if (!user.enabled) return problem(401, 'AUTH_INVALID_CREDENTIALS');
      sessionStorage.setItem(SESSION_KEY, user.id);
      addAudit(user.username, 'LOGIN_SUCCESS', null);
      return ok(loginResponse(user));
    },
    null,
  ],
  [
    'POST',
    /^\/auth\/refresh$/,
    () => {
      const id = sessionStorage.getItem(SESSION_KEY);
      const user = state.users.find((u) => u.id === id);
      return user ? ok(loginResponse(user)) : problem(401, 'AUTH_TOKEN_EXPIRED');
    },
    null,
  ],
  [
    'POST',
    /^\/auth\/logout$/,
    () => {
      sessionStorage.removeItem(SESSION_KEY);
      return { status: 204 };
    },
    null,
  ],
  ['GET', /^\/auth\/me$/, (req) => ok(currentUser(req)), 'VIEWER'],
  [
    'GET',
    /^\/system\/status$/,
    () => ok({ ml: { status: 'UP', runId: RUN_ID, latencyMs: 38 }, llm: { configured: false, provider: null }, activeRunId: RUN_ID, synthetic: true, serverTime: new Date().toISOString() }),
    'VIEWER',
  ],
  ['GET', /^\/overview$/, (req) => ok(A.overview(scopeOf(req.query))), 'VIEWER'],
  ['GET', /^\/timeline$/, (req) => ok(A.timeline(scopeOf(req.query))), 'VIEWER'],
  [
    'GET',
    /^\/alerts$/,
    (req) => {
      const r = filterAlerts(req.query);
      return Array.isArray(r) ? ok(paginate(r, req.query)) : r;
    },
    'VIEWER',
  ],
  [
    'GET',
    /^\/alerts\/export\.csv$/,
    (req) => {
      const r = filterAlerts(req.query);
      if (!Array.isArray(r)) return r;
      if (r.length > 100_000) return problem(413, 'EXPORT_TOO_LARGE');
      const cols = ['alert_id', 'scenario', 'host_id', 'first_ts', 'last_ts', 'event_count', 'max_score', 'severity', 'status', 'techniques', 'score_source', 'note'];
      const lines = r.map((a) =>
        [a.id, a.scenario, a.hostId, a.firstTs, a.lastTs, a.eventCount, a.maxScore, a.severity, a.status, a.techniques.map((t) => t.techniqueId).join(';'), a.scoreSource, a.note].map(csvCell).join(','),
      );
      const stamp = new Date().toISOString().split('').filter((c) => c >= '0' && c <= '9').join('').slice(0, 12);
      return {
        status: 200,
        raw: BOM + `${cols.join(',')}\n${lines.join('\n')}\n`,
        headers: { 'Content-Type': 'text/csv; charset=utf-8', 'Content-Disposition': `attachment; filename="alerts_${req.query.get('scenario') ?? 'T1'}_${stamp}.csv"` },
      };
    },
    'ANALYST',
  ],
  [
    'POST',
    /^\/alerts\/status:batch$/,
    (req) => {
      const { ids = [], status, note } = (req.body ?? {}) as { ids?: string[]; status: AlertStatus; note?: string };
      if (ids.length > 100) return problem(400, 'INPUT_INVALID', '', [{ field: 'ids', reason: 'max 100' }]);
      if (status === 'FALSE_POSITIVE' && !note) return problem(400, 'INPUT_INVALID', '', [{ field: 'note', reason: 'required' }]);
      const actor = currentUser(req)?.username ?? '?';
      const updated: string[] = [];
      const failed: { id: string; code: string }[] = [];
      ids.forEach((id) => {
        const a = findAlert(id);
        if (!a) return failed.push({ id, code: 'NOT_FOUND' });
        const err = setAlertStatus(a, status, note, actor);
        if (err) failed.push({ id, code: (err.body as { code: string }).code });
        else updated.push(id);
      });
      return ok({ updated, failed });
    },
    'ANALYST',
  ],
  [
    'GET',
    /^\/alerts\/([^/]+)$/,
    (_req, [id]) => {
      const a = findAlert(decodeURIComponent(id));
      if (!a) return problem(404, 'NOT_FOUND');
      const d = alertDetail(a);
      d.events.forEach((e) => eventIndex.set(e.event_uid, a));
      return ok(d);
    },
    'VIEWER',
  ],
  [
    'PATCH',
    /^\/alerts\/([^/]+)\/status$/,
    (req, [id]) => {
      const a = findAlert(decodeURIComponent(id));
      if (!a) return problem(404, 'NOT_FOUND');
      const { status, note } = req.body as { status: AlertStatus; note?: string };
      return setAlertStatus(a, status, note, currentUser(req)?.username ?? '?') ?? ok(a);
    },
    'ANALYST',
  ],
  [
    'POST',
    /^\/alerts\/([^/]+)\/explanations\/llm$/,
    (_req, [id]) => {
      const a = findAlert(decodeURIComponent(id));
      if (!a) return problem(404, 'NOT_FOUND');
      const now = Date.now();
      state.llmCalls = state.llmCalls.filter((t) => now - t < 60_000);
      if (state.llmCalls.length >= 10) return { ...problem(429, 'LLM_QUOTA_EXCEEDED'), headers: { 'Retry-After': '20' } };
      state.llmCalls.push(now);
      if (Math.random() < 0.15) return problem(503, 'LLM_UNAVAILABLE');
      const d = alertDetail(a);
      const cited = d.shapTop5.slice(0, 2).map((s) => s.feature).concat(['parent_process_name']);
      const faith = cited.filter((c) => d.shapTop5.some((s) => s.feature === c)).length / cited.length;
      return ok({
        summary: `Cảnh báo trên ${a.hostId}: ${a.eventCount} sự kiện có điểm ensemble tối đa ${a.maxScore.toFixed(3)}, gợi ý hành vi ${a.techniques[0]?.name ?? 'chưa xác định'}.`,
        reasons: d.shapTop5.slice(0, 3).map((s) => `${s.labelVi} (đóng góp ${s.contribution.toFixed(2)})`),
        suggestedActions: ['Xác minh tiến trình với chủ sở hữu host', 'Thu thập log bổ sung ±30 phút', 'Cân nhắc cô lập host nếu xác nhận'],
        citedFeatures: cited,
        faithfulness: faith,
        lowFaithfulness: faith < 0.6,
        promptVersion: 'v1',
        llmModel: 'gemini-mock',
        cached: false,
        createdAt: new Date().toISOString(),
      });
    },
    'ANALYST',
  ],
  [
    'GET',
    /^\/events\/([^/]+)\/context$/,
    (_req, [uid]) => {
      const a = eventIndex.get(uid);
      if (!a) return problem(404, 'NOT_FOUND');
      const ev = alertDetail(a).events.find((e) => e.event_uid === uid)!;
      return ok(contextEvents(a, ev));
    },
    'VIEWER',
  ],
  [
    'GET',
    /^\/hosts$/,
    (req) => {
      const rows = A.hostRows(scopeOf(req.query));
      const [field, dir] = (req.query.get('sort') ?? 'riskScore,desc').split(',');
      const k = field as keyof (typeof rows)[number];
      rows.sort((a, b) => {
        const va = a[k] ?? '';
        const vb = b[k] ?? '';
        return (va < vb ? -1 : va > vb ? 1 : 0) * (dir === 'asc' ? 1 : -1);
      });
      return ok(paginate(rows, req.query));
    },
    'VIEWER',
  ],
  [
    'GET',
    /^\/hosts\/([^/]+)\/timeline$/,
    (req, [id]) => {
      const t = A.hostTimeline(decodeURIComponent(id), scopeOf(req.query));
      return t ? ok(t) : problem(404, 'NOT_FOUND');
    },
    'VIEWER',
  ],
  ['GET', /^\/models$/, () => ok({ runId: RUN_ID, contractVersion: '1.0', synthetic: true, importedAt: '2026-11-29T07:03:12Z', models: MODEL_REGISTRY }), 'VIEWER'],
  ['GET', /^\/metrics$/, (req) => ok(A.metrics(req.query.get('scenario') ?? 'T1', req.query.get('variant') ?? 'full')), 'VIEWER'],
  [
    'GET',
    /^\/curves$/,
    (req) => ok(A.curves(req.query.get('scenario') ?? 'T1', (req.query.get('models') ?? '').split(',').filter(Boolean), (req.query.get('type') as 'roc' | 'pr') ?? 'roc')),
    'VIEWER',
  ],
  ['GET', /^\/confusion-grid$/, (req) => ok(A.confusionGrid(req.query.get('scenario') ?? 'T1', req.query.get('model') ?? 'ensemble')), 'VIEWER'],
  ['GET', /^\/ablation$/, () => ok(ABLATION), 'VIEWER'],
  ['GET', /^\/attack\/heatmap$/, (req) => ok(A.heatmap((req.query.get('mode') as 'count' | 'coverage') ?? 'count', scopeOf(req.query))), 'VIEWER'],
  ['GET', /^\/replay\/attack-library$/, () => ok(ATTACK_LIBRARY), 'ANALYST'],
  ['GET', /^\/replay\/hosts$/, (req) => ok(HOSTS[req.query.get('scenario') ?? 'T1'] ?? []), 'ANALYST'],
  ['GET', /^\/replay\/sessions$/, () => ok(state.replays), 'ANALYST'],
  [
    'POST',
    /^\/replay\/sessions$/,
    (req) => {
      const { scenario, speed, scoringMode } = req.body as { scenario: string; speed: number; scoringMode: 'ONLINE' | 'PRECOMPUTED' };
      if (!['T1', 'T2', 'T3'].includes(scenario)) return problem(400, 'INPUT_INVALID', '', [{ field: 'scenario', reason: 'T1|T2|T3' }]);
      const user = currentUser(req)!;
      if (state.replays.some((s) => s.owner === user.username && (s.state === 'PLAYING' || s.state === 'PAUSED' || s.state === 'READY'))) {
        return problem(409, 'REPLAY_INVALID_STATE', 'Mỗi người tối đa 1 phiên đang chạy');
      }
      const s: ReplaySession = {
        id: uuid(),
        owner: user.username,
        scenario,
        track: TRACK[scenario],
        speed,
        scoringMode,
        state: 'READY',
        cursor: 0,
        total: scenario === 'T2' ? 18_000 : 12_000,
        progress: 0,
        simTime: new Date(A.timeline({ scenario, from: null, to: null }).points[0].ts).toISOString(),
        createdAt: new Date().toISOString(),
        injections: [],
      };
      state.replays.unshift(s);
      addAudit(user.username, 'REPLAY_CREATE', `replay:${s.id}`);
      return ok(s, 201);
    },
    'ANALYST',
  ],
  [
    'GET',
    /^\/replay\/sessions\/([^/]+)$/,
    (_req, [id]) => {
      const s = state.replays.find((x) => x.id === id);
      return s ? ok(s) : problem(404, 'NOT_FOUND');
    },
    'ANALYST',
  ],
  [
    'POST',
    /^\/replay\/sessions\/([^/]+)\/(play|pause|stop)$/,
    (req, [id, cmd]) =>
      replayPatch(id, cmd, currentUser(req)!.username, (s) => {
        s.state = cmd === 'play' ? 'PLAYING' : cmd === 'pause' ? 'PAUSED' : 'STOPPED';
      }),
    'ANALYST',
  ],
  [
    'POST',
    /^\/replay\/sessions\/([^/]+)\/seek$/,
    (req, [id]) =>
      replayPatch(id, 'seek', currentUser(req)!.username, (s) => {
        const pct = Number((req.body as { seekPercent: number }).seekPercent);
        if (!(pct >= 0 && pct <= 100)) return problem(400, 'INPUT_INVALID', '', [{ field: 'seekPercent', reason: '0–100' }]);
        s.cursor = Math.round((s.total * pct) / 100);
        s.progress = s.cursor / s.total;
      }),
    'ANALYST',
  ],
  [
    'POST',
    /^\/replay\/sessions\/([^/]+)\/speed$/,
    (req, [id]) =>
      replayPatch(id, 'speed', currentUser(req)!.username, (s) => {
        s.speed = Number((req.body as { speed: number }).speed);
      }),
    'ANALYST',
  ],
  [
    'POST',
    /^\/replay\/sessions\/([^/]+)\/inject$/,
    (req, [id]) =>
      replayPatch(id, 'inject', currentUser(req)!.username, (s) => {
        const { attackScenarioId, targetHostId } = req.body as { attackScenarioId: string; targetHostId: string };
        const lib = ATTACK_LIBRARY.find((x) => x.attackScenarioId === attackScenarioId);
        if (!lib) return problem(404, 'NOT_FOUND');
        const inj = {
          attackScenarioId,
          techniqueId: lib.techniqueId,
          targetHostId,
          simTime: s.simTime ?? new Date().toISOString(),
          eventUids: Array.from({ length: lib.eventCount }, () => uuid().replace(/-/g, '')),
        };
        s.injections.push(inj);
        pendingInjections.push({ sessionId: s.id, inj, dueAt: Date.now() + 3000 });
      }),
    'ANALYST',
  ],
  ['GET', /^\/uploads$/, () => ok(state.uploads), 'ANALYST'],
  [
    'POST',
    /^\/uploads$/,
    (req) => {
      const form = req.body as FormData;
      const file = form.get('file') as File;
      const track = (form.get('track') as Track) ?? 'W';
      if (file.size > 50 * 1024 * 1024) return problem(413, 'UPLOAD_TOO_LARGE');
      const id = `up-${Math.random().toString(16).slice(2, 6)}`;
      const reject = /bad|invalid/i.test(file.name);
      const total = Math.max(50, Math.round(file.size / 120));
      const job: UploadJob = {
        id,
        owner: currentUser(req)!.username,
        fileName: file.name,
        track,
        state: reject ? 'REJECTED' : 'QUEUED',
        totalRows: total,
        validRows: reject ? 0 : total - 3,
        invalidRows: reject ? total : 3,
        processedRows: 0,
        progress: 0,
        scenario: `UPLOAD-${id}`,
        errors: reject ? [{ row: 1, field: 'ts', reason: 'Thiếu cột bắt buộc: ts' }] : [2, 41, 77].map((row) => ({ row, field: 'host_id', reason: 'Thiếu giá trị' })),
        unknownColumns: [],
        reason: reject ? 'Thiếu cột bắt buộc: ts' : null,
        createdAt: new Date().toISOString(),
        finishedAt: reject ? new Date().toISOString() : null,
      };
      state.uploads.unshift(job);
      addAudit(job.owner, 'UPLOAD_CREATE', `upload:${id}`);
      if (reject) return problem(422, 'UPLOAD_SCHEMA_INVALID', 'Thiếu cột bắt buộc: ts', [{ field: 'ts', reason: 'missing' }]);
      return ok(job, 201);
    },
    'ANALYST',
  ],
  [
    'DELETE',
    /^\/uploads\/([^/]+)$/,
    (_req, [id]) => {
      const job = state.uploads.find((j) => j.id === id);
      if (!job) return problem(404, 'NOT_FOUND');
      if (['RUNNING', 'QUEUED', 'VALIDATING'].includes(job.state)) return problem(409, 'JOB_INVALID_STATE');
      state.uploads = state.uploads.filter((j) => j.id !== id);
      delete state.alerts[job.scenario];
      return { status: 204 };
    },
    'ANALYST',
  ],
  ['GET', /^\/benchmark\/stats$/, () => ok(BENCH_STATS), 'VIEWER'],
  ['GET', /^\/benchmark\/datasheet$/, () => ok({ markdown: DATASHEET }), 'VIEWER'],
  ['GET', /^\/benchmark\/leakage$/, () => ok(LEAKAGE), 'VIEWER'],
  ['GET', /^\/benchmark\/split$/, () => ok({ T1: { method: 'time_60_20_20' }, T2: { method: 'original_by_host' }, T3: { method: 'T1 test + cấy' } }), 'VIEWER'],
  ['GET', /^\/settings$/, () => ok(state.settings), 'VIEWER'],
  [
    'PUT',
    /^\/settings$/,
    (req) => {
      const s = req.body as { b1: number; b2: number; b3: number; groupingWindowSeconds: number };
      if (!(s.b1 > 0 && s.b1 < s.b2 && s.b2 < s.b3 && s.b3 < 1) || s.groupingWindowSeconds < 10 || s.groupingWindowSeconds > 600) {
        return problem(400, 'INPUT_INVALID', '', [{ field: 'b1', reason: '0<b1<b2<b3<1' }]);
      }
      const before = { ...state.settings };
      const actor = currentUser(req)!.username;
      state.settings = { ...s, updatedAt: new Date().toISOString(), updatedBy: actor };
      addAudit(actor, 'SETTINGS_UPDATE', 'settings', before, state.settings);
      return ok(state.settings);
    },
    'ADMIN',
  ],
  ['GET', /^\/admin\/users$/, () => ok(state.users.map(({ password: _p, ...u }) => u)), 'ADMIN'],
  [
    'POST',
    /^\/admin\/users$/,
    (req) => {
      const { username, role } = req.body as { username: string; role: Role };
      if (state.users.some((u) => u.username === username)) return problem(400, 'INPUT_INVALID', '', [{ field: 'username', reason: 'đã tồn tại' }]);
      const u = { id: uuid(), username, role, enabled: true, locked: false, lockedUntil: null, createdAt: new Date().toISOString() };
      state.users.push(u);
      addAudit(currentUser(req)!.username, 'USER_CREATE', `user:${username}`);
      return ok(u, 201);
    },
    'ADMIN',
  ],
  [
    'PATCH',
    /^\/admin\/users\/([^/]+)$/,
    (req, [id]) => {
      const u = state.users.find((x) => x.id === id);
      if (!u) return problem(404, 'NOT_FOUND');
      const me = currentUser(req)!;
      const p = req.body as { role?: Role; enabled?: boolean; unlock?: boolean };
      if (u.id === me.id && (p.enabled === false || (p.role && p.role !== 'ADMIN'))) return problem(403, 'ACCESS_DENIED', 'Không thể tự khóa/hạ quyền');
      if (p.role) u.role = p.role;
      if (p.enabled !== undefined) u.enabled = p.enabled;
      if (p.unlock) {
        u.locked = false;
        u.lockedUntil = null;
      }
      addAudit(me.username, 'USER_UPDATE', `user:${u.username}`, null, p);
      return ok(u);
    },
    'ADMIN',
  ],
  ['GET', /^\/admin\/imports$/, () => ok(state.imports), 'ADMIN'],
  ['GET', /^\/admin\/imports\/available$/, () => ok(state.available), 'ADMIN'],
  [
    'POST',
    /^\/admin\/imports$/,
    (req) => {
      const { runId } = req.body as { runId: string };
      const av = state.available.find((a) => a.runId === runId);
      if (!av) return problem(404, 'NOT_FOUND');
      if (av.contractVersion !== '1.0') return problem(422, 'IMPORT_VERSION_MISMATCH');
      if (av.alreadyImported) return problem(409, 'IMPORT_DUPLICATE');
      const job = { id: uuid(), runId, sha256: uuid().replace(/-/g, '').repeat(2).slice(0, 64), contractVersion: '1.0', status: 'RUNNING' as const, active: false, counts: {}, error: null, createdAt: new Date().toISOString(), finishedAt: null };
      state.imports.unshift(job);
      addAudit(currentUser(req)!.username, 'IMPORT_ARTIFACT', `run:${runId}`);
      setTimeout(() => {
        Object.assign(job, { status: 'SUCCEEDED', counts: { events: 501_220, predictions: 3_508_540, alerts: 452 }, finishedAt: new Date().toISOString() });
        av.alreadyImported = true;
      }, 5000);
      return ok(job, 202);
    },
    'ADMIN',
  ],
  [
    'POST',
    /^\/admin\/imports\/([^/]+)\/activate$/,
    (_req, [id]) => {
      const job = state.imports.find((i) => i.id === id);
      if (!job) return problem(404, 'NOT_FOUND');
      if (job.status !== 'SUCCEEDED') return problem(409, 'JOB_INVALID_STATE');
      state.imports.forEach((i) => (i.active = i.id === id));
      return ok(job);
    },
    'ADMIN',
  ],
  [
    'GET',
    /^\/admin\/audit$/,
    (req) => {
      const actor = req.query.get('actor');
      const action = req.query.get('action');
      const rows = state.audit.filter((a) => (!actor || a.actor.includes(actor)) && (!action || a.action.includes(action)));
      return ok(paginate(rows, req.query));
    },
    'ADMIN',
  ],
];

export const pendingInjections: { sessionId: string; inj: ReplaySession['injections'][number]; dueAt: number }[] = [];

export function handle(req: MockRequest): MockResponse {
  for (const [method, re, fn, minRole] of routes) {
    if (method !== req.method) continue;
    const m = re.exec(req.path);
    if (!m) continue;
    if (minRole) {
      const user = currentUser(req);
      if (!user) return problem(401, 'AUTH_TOKEN_EXPIRED');
      if (RANK[user.role] < RANK[minRole]) return problem(403, 'ACCESS_DENIED');
    }
    return fn(req, m.slice(1));
  }
  return problem(404, 'NOT_FOUND', `Mock chưa hỗ trợ ${req.method} ${req.path}`);
}

export { allAlerts };
