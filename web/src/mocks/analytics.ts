import type {
  AlertSummary,
  ConfusionGrid,
  CurveSeries,
  Heatmap,
  HostRow,
  HostTimeline,
  MetricsResponse,
  Overview,
  Severity,
  Timeline,
} from '@/api/types';
import { MODEL_REGISTRY, TACTICS, TECHNIQUES } from './catalog';
import { HOSTS, RUN_ID, scenarioRange, state, TAU, TRACK } from './db';
import { createRng, hashString } from './rng';
import { mitreUrl } from '@/lib/format';

export interface ScopeQ {
  scenario: string;
  from: number | null;
  to: number | null;
}

export function inScope(a: AlertSummary, s: ScopeQ): boolean {
  const t = Date.parse(a.lastTs);
  return (s.scenario === 'ALL' || a.scenario === s.scenario) && (s.from == null || t >= s.from) && (s.to == null || t <= s.to);
}

const SEV_RANK: Record<Severity, number> = { LOW: 1, MEDIUM: 2, HIGH: 3, CRITICAL: 4 };
const EVENTS_PER_ALERT = 1100;

function fraction(s: ScopeQ): number {
  const [a, b] = scenarioRange(s.scenario);
  const from = Math.max(a, s.from ?? a);
  const to = Math.min(b, s.to ?? b);
  return Math.max(0, Math.min(1, (to - from) / (b - a || 1)));
}

export function overview(s: ScopeQ): Overview {
  const alerts = (state.alerts[s.scenario] ?? []).filter((a) => inScope(a, s));
  const sev: Record<Severity, number> = { LOW: 0, MEDIUM: 0, HIGH: 0, CRITICAL: 0 };
  alerts.forEach((a) => (sev[a.severity] += 1));
  const base = (state.alerts[s.scenario]?.length ?? 0) * EVENTS_PER_ALERT;
  const totalEvents = Math.round(base * fraction(s)) + (s.scenario === 'LIVE' ? liveEventCount : 0);
  const anomalies = alerts.reduce((n, a) => n + a.eventCount, 0);
  const hostMap = new Map<string, { alerts: number; max: number }>();
  alerts.forEach((a) => {
    const h = hostMap.get(a.hostId) ?? { alerts: 0, max: 0 };
    hostMap.set(a.hostId, { alerts: h.alerts + 1, max: Math.max(h.max, a.maxScore) });
  });
  const techMap = new Map<string, { techniqueId: string; name: string; tactic: string; count: number }>();
  alerts.forEach((a) =>
    a.techniques.forEach((t) => {
      const e = techMap.get(t.techniqueId) ?? { techniqueId: t.techniqueId, name: t.name, tactic: t.tactic, count: 0 };
      e.count += 1;
      techMap.set(t.techniqueId, e);
    }),
  );
  const labeled = ['T1', 'T2', 'T3'].includes(s.scenario);
  return {
    scenario: s.scenario,
    runId: RUN_ID,
    synthetic: true,
    kpi: {
      totalEvents,
      anomalies,
      anomalyRate: totalEvents ? anomalies / totalEvents : null,
      openAlerts: alerts.filter((a) => a.status === 'NEW' || a.status === 'ACKNOWLEDGED').length,
      criticalAlerts: sev.CRITICAL,
      hosts: (HOSTS[s.scenario] ?? [...hostMap.keys()]).length,
      scoreSources: {
        ONLINE: alerts.filter((a) => a.scoreSource === 'ONLINE').length * 9,
        PRECOMPUTED: totalEvents - alerts.filter((a) => a.scoreSource === 'ONLINE').length * 9,
        UNSCORED: s.scenario === 'LIVE' ? 2 : 0,
      },
      precision: labeled ? { T1: 0.8123, T2: 0.4417, T3: 0.7702 }[s.scenario] : null,
      recall: labeled ? { T1: 0.7741, T2: 0.6035, T3: 0.6912 }[s.scenario] : null,
    },
    severityCounts: sev,
    topHosts: [...hostMap.entries()]
      .map(([hostId, v]) => ({ hostId, alerts: v.alerts, riskScore: Math.round(v.max * 100) }))
      .sort((a, b) => b.riskScore - a.riskScore || b.alerts - a.alerts)
      .slice(0, 5),
    topTechniques: [...techMap.values()].sort((a, b) => b.count - a.count).slice(0, 5),
    latestAlerts: [...alerts].sort((a, b) => Date.parse(b.lastTs) - Date.parse(a.lastTs)).slice(0, 10),
  };
}

export let liveEventCount = 0;
export function bumpLiveEvents(n: number): void {
  liveEventCount += n;
}

const BUCKETS: [string, number][] = [
  ['1m', 60_000],
  ['5m', 300_000],
  ['1h', 3_600_000],
  ['1d', 86_400_000],
];

export function timeline(s: ScopeQ): Timeline {
  const [a, b] = scenarioRange(s.scenario);
  const from = s.from ?? a;
  const to = s.to ?? b;
  const span = Math.max(to - from, 60_000);
  const [bucket, size] = BUCKETS.find(([, ms]) => span / ms <= 500) ?? BUCKETS[3];
  const alerts = (state.alerts[s.scenario] ?? []).filter((x) => inScope(x, { ...s, from, to }));
  const points = [];
  const r = createRng(hashString(`tl-${s.scenario}`));
  for (let t = Math.floor(from / size) * size; t <= to; t += size) {
    const inB = alerts.filter((x) => {
      const ts = Date.parse(x.lastTs);
      return ts >= t && ts < t + size;
    });
    const hour = new Date(t).getUTCHours();
    const diurnal = 0.6 + 0.4 * Math.sin(((hour - 3) / 24) * Math.PI * 2);
    const base = (EVENTS_PER_ALERT * (state.alerts[s.scenario]?.length ?? 4) * size) / (b - a || 1);
    points.push({
      ts: new Date(t).toISOString(),
      events: Math.max(0, Math.round(base * diurnal * (0.85 + r.next() * 0.3))),
      anomalies: inB.reduce((n, x) => n + x.eventCount, 0),
      alerts: inB.length,
      critical: inB.filter((x) => x.severity === 'CRITICAL').length,
    });
  }
  return { bucket, points };
}

export function hostRows(s: ScopeQ): HostRow[] {
  const hosts = HOSTS[s.scenario] ?? [...new Set((state.alerts[s.scenario] ?? []).map((a) => a.hostId))];
  const alerts = (state.alerts[s.scenario] ?? []).filter((a) => inScope(a, s));
  return hosts.map((hostId) => {
    const mine = alerts.filter((a) => a.hostId === hostId);
    const r = createRng(hashString(`host-${hostId}`));
    const maxSev = mine.reduce<Severity | null>((m, a) => (!m || SEV_RANK[a.severity] > SEV_RANK[m] ? a.severity : m), null);
    const maxScore = mine.reduce((m, a) => Math.max(m, a.maxScore), r.next() * 0.7);
    return {
      hostId,
      osFamily: TRACK[s.scenario] === 'L' ? 'linux' : 'windows',
      events: Math.round(r.int(8_000, 60_000) * fraction(s)),
      anomalies: mine.reduce((n, a) => n + a.eventCount, 0),
      alerts: mine.length,
      openAlerts: mine.filter((a) => a.status === 'NEW' || a.status === 'ACKNOWLEDGED').length,
      maxSeverity: maxSev,
      riskScore: Math.round(maxScore * 100),
      lastSeen: mine[0]?.lastTs ?? new Date(scenarioRange(s.scenario)[1]).toISOString(),
    };
  });
}

export function hostTimeline(hostId: string, s: ScopeQ): HostTimeline | null {
  const scenario = Object.keys(HOSTS).find((k) => HOSTS[k].includes(hostId) && k === s.scenario) ?? Object.keys(HOSTS).find((k) => HOSTS[k].includes(hostId));
  if (!scenario) return null;
  const tau = TAU[scenario];
  const [a, b] = scenarioRange(scenario);
  const from = s.from ?? a;
  const to = s.to ?? b;
  const alerts = (state.alerts[scenario] ?? []).filter((x) => x.hostId === hostId && inScope(x, { scenario, from, to }));
  const r = createRng(hashString(`ht-${hostId}`));
  const points: HostTimeline['points'] = [];
  for (let i = 0; i < 1500; i++) {
    const ts = from + r.next() * (to - from);
    points.push({ ts: new Date(ts).toISOString(), eventUid: r.hex(64), ensemble: Math.pow(r.next(), 2.2) * tau * 0.98, isAnomaly: false, eventCode: r.pick(['1', '3', '11']), processName: r.pick(['svchost.exe', 'chrome.exe', 'bash']) });
  }
  alerts.forEach((al) => {
    for (let k = 0; k < al.eventCount; k++) {
      const ens = k === 0 ? al.maxScore : tau + (al.maxScore - tau) * r.next();
      const m = (ens - tau) / (1 - tau);
      points.push({
        ts: new Date(Date.parse(al.firstTs) + k * 5000).toISOString(),
        eventUid: r.hex(64),
        ensemble: ens,
        isAnomaly: true,
        eventCode: '10',
        processName: 'powershell.exe',
        severity: m < state.settings.b1 ? 'LOW' : m < state.settings.b2 ? 'MEDIUM' : m < state.settings.b3 ? 'HIGH' : 'CRITICAL',
      });
    }
  });
  points.sort((x, y) => Date.parse(x.ts) - Date.parse(y.ts));
  return { hostId, tau, points, alerts };
}

const METRIC_NAMES = ['precision', 'recall', 'f1', 'fpr', 'auc_roc', 'auc_pr', 'precision_at_100', 'train_seconds', 'infer_ms_per_1000'];

function modelQuality(modelId: string, scenario: string): number {
  const base: Record<string, number> = { iforest: 0.62, pca: 0.55, rf: 0.83, xgb: 0.86, deeplog: 0.7, ensemble: 0.88 };
  const adj = scenario === 'T2' ? -0.12 : scenario === 'T3' ? -0.06 : 0;
  return Math.max(0.2, Math.min(0.97, (base[modelId] ?? 0.6) + adj));
}

function trackModels(scenario: string) {
  return MODEL_REGISTRY.filter((m) => m.track === TRACK[scenario]);
}

export function metrics(scenario: string, variant: string): MetricsResponse {
  const rows = trackModels(scenario).map((m) => {
    const q = modelQuality(m.modelId, scenario) - (variant === 'dedup' ? 0.03 : 0);
    const r = createRng(hashString(`m-${scenario}-${variant}-${m.modelId}`));
    const val = (mean: number, std: number) => ({ mean: Math.round(mean * 10000) / 10000, std: Math.round(std * 10000) / 10000, status: 'OK' as const });
    if (m.status !== 'OK') {
      return {
        modelId: m.modelId,
        nSeeds: 0,
        status: 'N/A',
        reason: m.reason,
        metrics: Object.fromEntries(METRIC_NAMES.map((n) => [n, { mean: null, std: null, status: 'N/A' as const, reason: m.reason }])),
      };
    }
    const deterministic = m.modelId === 'pca';
    const std = () => (deterministic ? 0 : 0.004 + r.next() * 0.012);
    return {
      modelId: m.modelId,
      nSeeds: deterministic ? 1 : 3,
      status: 'OK',
      reason: null,
      metrics: {
        precision: !m.supervised && scenario === 'T2' && m.modelId === 'pca' ? { mean: null, std: null, status: 'N/A' as const, reason: 'ZERO_DENOMINATOR' } : val(q - 0.02 + r.next() * 0.04, std()),
        recall: val(q - 0.06 + r.next() * 0.05, std()),
        f1: val(q - 0.04, std()),
        fpr: val(0.002 + (1 - q) * 0.02, std() / 10),
        auc_roc: val(Math.min(0.995, q + 0.09), std()),
        auc_pr: val(q - 0.01, std()),
        precision_at_100: scenario === 'T2' && m.modelId === 'deeplog' ? { mean: null, std: null, status: 'N/A' as const, reason: 'TEST_TOO_SMALL' } : val(Math.min(1, q + 0.05), std()),
        train_seconds: val(m.supervised ? 40 + r.next() * 200 : 5 + r.next() * 30, r.next() * 3),
        infer_ms_per_1000: val(m.modelId === 'deeplog' ? 180 + r.next() * 40 : 3 + r.next() * 12, r.next()),
      },
    };
  });
  return {
    scenario,
    variant,
    policy: scenario === 'T2' ? 'P2' : 'P1',
    metricNames: METRIC_NAMES,
    rows,
    perTechnique:
      scenario === 'T3'
        ? TECHNIQUES.slice(0, 8).map((t, i) => {
            const total = 6 + (i % 4) * 3;
            const detected = i === 3 ? 0 : i === 5 ? 2 : total - (i % 3);
            return { techniqueId: t.techniqueId, name: t.name, recall: detected / total, detected, total, leakageFlag: i === 1 };
          })
        : undefined,
  };
}

export function curves(scenario: string, models: string[], type: 'roc' | 'pr'): { series: CurveSeries[] } {
  return {
    series: models
      .filter((m) => trackModels(scenario).some((x) => x.modelId === m && x.status === 'OK'))
      .map((modelId) => {
        const q = modelQuality(modelId, scenario);
        const k = 1 + q * 12;
        const pts: [number, number][] = [];
        for (let i = 0; i <= 50; i++) {
          const x = i / 50;
          if (type === 'roc') pts.push([x, Math.round((1 - Math.pow(1 - x, k)) * 1000) / 1000]);
          else pts.push([x, Math.round(Math.max(0.05, q + (1 - q) * 0.9 - Math.pow(x, 3 + q * 4) * (q * 0.9)) * 1000) / 1000]);
        }
        const auc = type === 'roc' ? 1 - 1 / (k + 1) : q - 0.01;
        return { modelId, type, points: pts, auc: Math.round(auc * 10000) / 10000 };
      }),
  };
}

export function confusionGrid(scenario: string, modelId: string): ConfusionGrid {
  const m = trackModels(scenario).find((x) => x.modelId === modelId);
  const pos = 1200;
  const neg = 95_000;
  const q = modelQuality(modelId, scenario);
  const rows = Array.from({ length: 101 }, (_, i) => {
    const t = i / 100;
    const tpr = 1 - Math.pow(t, 6 + q * 20);
    const fpr = Math.pow(1 - t, 1 + q * 30);
    const tp = Math.round(pos * tpr);
    const fp = Math.round(neg * fpr);
    const fn = pos - tp;
    const tn = neg - fp;
    const precision = tp + fp ? tp / (tp + fp) : null;
    const recall = tp / pos;
    const f1 = precision != null && precision + recall > 0 ? (2 * precision * recall) / (precision + recall) : null;
    return { threshold: t, tp, fp, tn, fn, precision, recall, f1, fpr: fp / neg };
  });
  return { modelId, tau: m?.tau ?? null, rows };
}

export function heatmap(mode: 'count' | 'coverage', s: ScopeQ): Heatmap {
  if (mode === 'coverage') {
    if (s.scenario !== 'T3') return { mode, tactics: TACTICS, cells: [], note: 'Chỉ T3' };
    return {
      mode,
      tactics: TACTICS,
      cells: (metrics('T3', 'full').perTechnique ?? []).map((p) => {
        const t = TECHNIQUES.find((x) => x.techniqueId === p.techniqueId)!;
        return { tactic: t.tactic, techniqueId: t.techniqueId, name: t.name, count: p.total, detected: p.detected, missed: p.total - p.detected, recall: p.recall, leakageFlag: p.leakageFlag, url: mitreUrl(t.techniqueId) };
      }),
    };
  }
  const map = new Map<string, Heatmap['cells'][number]>();
  (state.alerts[s.scenario] ?? [])
    .filter((a) => inScope(a, s))
    .forEach((a) =>
      a.techniques
        .filter((t) => t.confidence === 'HIGH' || t.confidence === 'MEDIUM')
        .forEach((t) => {
          const key = `${t.tactic}|${t.techniqueId}`;
          const c = map.get(key) ?? { tactic: t.tactic, techniqueId: t.techniqueId, name: t.name, count: 0, url: mitreUrl(t.techniqueId) };
          c.count += 1;
          map.set(key, c);
        }),
    );
  return { mode, tactics: TACTICS, cells: [...map.values()] };
}
