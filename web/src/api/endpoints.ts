import { api, apiRequest, buildQuery } from './client';
import type {
  AblationResponse,
  AdminUser,
  AlertDetail,
  AlertStatus,
  AlertSummary,
  ArtifactImport,
  AttackLibraryItem,
  AuditEntry,
  AvailableArtifact,
  BatchStatusResult,
  BenchStats,
  ConfusionGrid,
  CurvesResponse,
  EventContext,
  Heatmap,
  HostRow,
  HostTimeline,
  LeakageReport,
  LlmExplanation,
  LoginResponse,
  MetricsResponse,
  ModelsResponse,
  Overview,
  Page,
  ReplaySession,
  Role,
  ScoringMode,
  Settings,
  SystemStatus,
  Timeline,
  Track,
  UploadJob,
  User,
} from './types';
import type { AlertFilters } from '@/lib/alertFilters';
import { alertFiltersToQuery } from '@/lib/alertFilters';

export interface Scope {
  scenario: string;
  from?: string | null;
  to?: string | null;
}

const scopeQuery = (s: Scope) => ({ scenario: s.scenario, from: s.from, to: s.to });

export const authApi = {
  login: (username: string, password: string) => api.post<LoginResponse>('/auth/login', { username, password }),
  logout: () => api.post<void>('/auth/logout'),
  me: () => api.get<User>('/auth/me'),
};

export const overviewApi = {
  overview: (s: Scope) => api.get<Overview>('/overview', scopeQuery(s)),
  timeline: (s: Scope, bucket = 'auto') => api.get<Timeline>('/timeline', { ...scopeQuery(s), bucket }),
};

export const alertsApi = {
  list: (f: AlertFilters) => api.get<Page<AlertSummary>>('/alerts', alertFiltersToQuery(f)),
  detail: (id: string) => api.get<AlertDetail>(`/alerts/${encodeURIComponent(id)}`),
  setStatus: (id: string, status: AlertStatus, note?: string) =>
    api.patch<AlertSummary>(`/alerts/${encodeURIComponent(id)}/status`, { status, note: note || undefined }),
  batchStatus: (ids: string[], status: AlertStatus, note?: string) =>
    api.post<BatchStatusResult>('/alerts/status:batch', { ids, status, note: note || undefined }),
  explainLlm: (id: string, force = false) =>
    api.post<LlmExplanation>(`/alerts/${encodeURIComponent(id)}/explanations/llm`, { force }),
  exportCsv: (f: AlertFilters) =>
    apiRequest<Response>('/alerts/export.csv', { query: alertFiltersToQuery(f, false), raw: true }),
  exportUrl: (f: AlertFilters) => `/alerts/export.csv${buildQuery(alertFiltersToQuery(f, false))}`,
};

export const eventsApi = {
  context: (uid: string) => api.get<EventContext>(`/events/${encodeURIComponent(uid)}/context`),
};

export const hostsApi = {
  list: (s: Scope, page: number, size: number, sort: string) =>
    api.get<Page<HostRow>>('/hosts', { ...scopeQuery(s), page, size, sort }),
  timeline: (id: string, s: Scope) => api.get<HostTimeline>(`/hosts/${encodeURIComponent(id)}/timeline`, scopeQuery(s)),
};

export const modelsApi = {
  models: () => api.get<ModelsResponse>('/models'),
  metrics: (scenario: string, variant: string) => api.get<MetricsResponse>('/metrics', { scenario, variant }),
  curves: (scenario: string, models: string[], type: 'roc' | 'pr') =>
    api.get<CurvesResponse>('/curves', { scenario, models, type }),
  confusionGrid: (scenario: string, model: string) => api.get<ConfusionGrid>('/confusion-grid', { scenario, model }),
  ablation: () => api.get<AblationResponse>('/ablation'),
};

export const attackApi = {
  heatmap: (mode: 'count' | 'coverage', s: Scope) => api.get<Heatmap>('/attack/heatmap', { mode, ...scopeQuery(s) }),
};

export const replayApi = {
  create: (scenario: string, speed: number, scoringMode: ScoringMode) =>
    api.post<ReplaySession>('/replay/sessions', { scenario, speed, scoringMode }),
  list: () => api.get<ReplaySession[]>('/replay/sessions'),
  get: (id: string) => api.get<ReplaySession>(`/replay/sessions/${id}`),
  command: (id: string, cmd: 'play' | 'pause' | 'stop') => api.post<ReplaySession>(`/replay/sessions/${id}/${cmd}`),
  seek: (id: string, seekPercent: number) => api.post<ReplaySession>(`/replay/sessions/${id}/seek`, { seekPercent }),
  speed: (id: string, speed: number) => api.post<ReplaySession>(`/replay/sessions/${id}/speed`, { speed }),
  inject: (id: string, attackScenarioId: string, targetHostId: string) =>
    api.post<ReplaySession>(`/replay/sessions/${id}/inject`, { attackScenarioId, targetHostId }),
  library: () => api.get<AttackLibraryItem[]>('/replay/attack-library'),
  hosts: (scenario: string) => api.get<string[]>('/replay/hosts', { scenario }),
};

export const uploadsApi = {
  create: (file: File, track: Track) => {
    const form = new FormData();
    form.append('file', file);
    form.append('track', track);
    return apiRequest<UploadJob>('/uploads', { method: 'POST', body: form });
  },
  list: () => api.get<UploadJob[]>('/uploads'),
  get: (id: string) => api.get<UploadJob>(`/uploads/${id}`),
  remove: (id: string) => api.delete<void>(`/uploads/${id}`),
};

export const benchmarkApi = {
  stats: () => api.get<BenchStats>('/benchmark/stats'),
  datasheet: () => api.get<{ markdown: string }>('/benchmark/datasheet'),
  leakage: () => api.get<LeakageReport>('/benchmark/leakage'),
  split: () => api.get<Record<string, { method: string; boundaries?: Record<string, unknown> }>>('/benchmark/split'),
};

export interface AuditQuery {
  actor?: string;
  action?: string;
  from?: string | null;
  to?: string | null;
  page: number;
  size: number;
}

export const adminApi = {
  users: () => api.get<AdminUser[]>('/admin/users'),
  createUser: (username: string, password: string, role: Role) =>
    api.post<AdminUser>('/admin/users', { username, password, role }),
  updateUser: (id: string, patch: { role?: Role; enabled?: boolean; password?: string; unlock?: boolean }) =>
    api.patch<AdminUser>(`/admin/users/${id}`, patch),
  imports: () => api.get<ArtifactImport[]>('/admin/imports'),
  available: () => api.get<AvailableArtifact[]>('/admin/imports/available'),
  startImport: (runId: string) => api.post<ArtifactImport>('/admin/imports', { runId }),
  activate: (id: string) => api.post<ArtifactImport>(`/admin/imports/${id}/activate`),
  audit: (q: AuditQuery) => api.get<Page<AuditEntry>>('/admin/audit', { ...q }),
};

export const settingsApi = {
  get: () => api.get<Settings>('/settings'),
  put: (s: Pick<Settings, 'b1' | 'b2' | 'b3' | 'groupingWindowSeconds'>) => api.put<Settings>('/settings', s),
};

export const systemApi = {
  status: () => api.get<SystemStatus>('/system/status'),
};
