import type { AlertStatus, ScoreSource, Severity } from '@/api/types';
import {
  ALERT_STATUSES,
  DEFAULT_PAGE_SIZE,
  DEFAULT_SCENARIO,
  PAGE_SIZES,
  SCORE_SOURCES,
  SEARCH_MAX_LENGTH,
  SEVERITIES,
} from './constants';

export type AlertSortField = 'lastTs' | 'maxScore';
export type SortDir = 'asc' | 'desc';

export interface AlertFilters {
  scenario: string;
  from: string | null;
  to: string | null;
  host: string;
  severity: Severity[];
  status: AlertStatus[];
  technique: string;
  topModel: string;
  scoreSource: ScoreSource | '';
  q: string;
  page: number;
  size: number;
  sort: AlertSortField;
  dir: SortDir;
}

export const DEFAULT_ALERT_FILTERS: AlertFilters = {
  scenario: DEFAULT_SCENARIO,
  from: null,
  to: null,
  host: '',
  severity: [],
  status: [],
  technique: '',
  topModel: '',
  scoreSource: '',
  q: '',
  page: 0,
  size: DEFAULT_PAGE_SIZE,
  sort: 'lastTs',
  dir: 'desc',
};

function parseList<T extends string>(raw: string | null, allowed: readonly T[]): T[] {
  if (!raw) return [];
  return raw
    .split(',')
    .map((s) => s.trim().toUpperCase())
    .filter((s): s is T => (allowed as readonly string[]).includes(s));
}

function parseIso(raw: string | null): string | null {
  if (!raw) return null;
  return Number.isNaN(Date.parse(raw)) ? null : raw;
}

function parseIntParam(raw: string | null, fallback: number): number {
  const n = Number(raw);
  return raw !== null && Number.isInteger(n) && n >= 0 ? n : fallback;
}

/** URL → bộ lọc. Giá trị sai bị bỏ qua (dùng mặc định). */
export function parseAlertFilters(params: URLSearchParams): AlertFilters {
  const size = parseIntParam(params.get('size'), DEFAULT_PAGE_SIZE);
  let from = parseIso(params.get('from'));
  let to = parseIso(params.get('to'));
  if (from && to && Date.parse(from) >= Date.parse(to)) {
    from = null;
    to = null;
  }
  const [sortField, sortDir] = (params.get('sort') ?? '').split(',');
  const scoreSource = (params.get('scoreSource') ?? '').toUpperCase();
  return {
    scenario: params.get('scenario') || DEFAULT_SCENARIO,
    from,
    to,
    host: params.get('host') ?? '',
    severity: parseList(params.get('severity'), SEVERITIES),
    status: parseList(params.get('status'), ALERT_STATUSES),
    technique: params.get('technique') ?? '',
    topModel: params.get('topModel') ?? '',
    scoreSource: (SCORE_SOURCES as string[]).includes(scoreSource) ? (scoreSource as ScoreSource) : '',
    q: (params.get('q') ?? '').slice(0, SEARCH_MAX_LENGTH),
    page: parseIntParam(params.get('page'), 0),
    size: (PAGE_SIZES as readonly number[]).includes(size) ? size : DEFAULT_PAGE_SIZE,
    sort: sortField === 'maxScore' ? 'maxScore' : 'lastTs',
    dir: sortDir === 'asc' ? 'asc' : 'desc',
  };
}

/** Bộ lọc → URLSearchParams (giữ tham số khác như alertId). Chỉ ghi giá trị khác mặc định. */
export function writeAlertFilters(f: AlertFilters, base?: URLSearchParams): URLSearchParams {
  const p = new URLSearchParams(base);
  const set = (key: string, value: string, isDefault: boolean) => {
    if (isDefault || !value) p.delete(key);
    else p.set(key, value);
  };
  set('scenario', f.scenario, false);
  set('from', f.from ?? '', !f.from);
  set('to', f.to ?? '', !f.to);
  set('host', f.host, !f.host);
  set('severity', f.severity.join(','), f.severity.length === 0);
  set('status', f.status.join(','), f.status.length === 0);
  set('technique', f.technique, !f.technique);
  set('topModel', f.topModel, !f.topModel);
  set('scoreSource', f.scoreSource, !f.scoreSource);
  set('q', f.q, !f.q);
  set('page', String(f.page), f.page === 0);
  set('size', String(f.size), f.size === DEFAULT_PAGE_SIZE);
  set('sort', `${f.sort},${f.dir}`, f.sort === 'lastTs' && f.dir === 'desc');
  return p;
}

/** Bộ lọc → tham số truy vấn API /alerts */
export function alertFiltersToQuery(f: AlertFilters, withPaging = true): Record<string, string | number | undefined> {
  const q: Record<string, string | number | undefined> = {
    scenario: f.scenario,
    from: f.from ?? undefined,
    to: f.to ?? undefined,
    host: f.host || undefined,
    severity: f.severity.length ? f.severity.join(',') : undefined,
    status: f.status.length ? f.status.join(',') : undefined,
    technique: f.technique || undefined,
    topModel: f.topModel || undefined,
    scoreSource: f.scoreSource || undefined,
    q: f.q || undefined,
  };
  if (withPaging) {
    q.page = f.page;
    q.size = f.size;
    q.sort = `${f.sort},${f.dir}`;
  }
  return q;
}

export function countActiveFilters(f: AlertFilters): number {
  return [f.host, f.technique, f.topModel, f.scoreSource, f.q].filter(Boolean).length + f.severity.length + f.status.length;
}
