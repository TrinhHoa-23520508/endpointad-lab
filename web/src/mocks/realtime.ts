import type { LiveEvent } from '@/api/types';
import { TopicRegistry } from '@/realtime/TopicRegistry';
import type { ConnectionStatus, MessageHandler, RealtimeClient } from '@/realtime/types';
import { bumpLiveEvents } from './analytics';
import { mockBus } from './bus';
import { HOSTS, makeAlert, state, TAU } from './db';
import { pendingInjections } from './handlers';

const TICK_MS = 250;
let liveIdx = 1000;

function randomHex(n: number): string {
  return Array.from({ length: n }, () => Math.floor(Math.random() * 16).toString(16)).join('');
}

function makeLiveEvents(scenario: string, count: number, simTime?: number): LiveEvent[] {
  const tau = TAU[scenario] ?? 0.95;
  return Array.from({ length: count }, () => {
    const anomalous = Math.random() < 0.01;
    const ensemble = anomalous ? tau + Math.random() * (1 - tau) : Math.random() * tau * 0.9;
    return {
      eventUid: randomHex(64),
      ts: new Date(simTime ?? Date.now()).toISOString(),
      hostId: (HOSTS[scenario] ?? HOSTS.LIVE)[Math.floor(Math.random() * (HOSTS[scenario] ?? HOSTS.LIVE).length)],
      scenario,
      ensemble,
      isAnomaly: anomalous,
      scoreSource: 'ONLINE',
      scoreStatus: 'SCORED',
    };
  });
}

function emitAlert(scenario: string, hostId: string | undefined, injected: boolean, techniqueId?: string): void {
  const a = makeAlert(scenario === 'LIVE' ? 'LIVE' : scenario, liveIdx++, Date.now(), {
    status: 'NEW',
    note: null,
    scoreSource: 'ONLINE',
    ...(hostId ? { hostId } : {}),
  });
  if (injected && techniqueId) {
    a.injected = true;
    a.techniques = [{ techniqueId, name: techniqueId, tactic: 'Credential Access', confidence: 'HIGH', source: 'injected' }];
    a.severity = a.severity === 'LOW' || a.severity === 'MEDIUM' ? 'HIGH' : a.severity;
  }
  a.scenario = scenario;
  (state.alerts[scenario] ??= []).unshift(a);
  mockBus.publish('/topic/alerts', { type: 'CREATED', alert: a });
}

let ticks = 0;

/** Giả lập server: luồng LIVE, tiến trình phát lại, tiến độ upload, kết quả chèn tấn công */
function tick(): void {
  ticks += 1;
  if (ticks % 4 === 0) {
    const n = 2 + Math.floor(Math.random() * 6);
    bumpLiveEvents(n);
    mockBus.publish('/topic/events', { batch: makeLiveEvents('LIVE', n) });
    if (Math.random() < 0.05) emitAlert('LIVE', undefined, false);
  }
  for (const s of state.replays) {
    if (s.state !== 'PLAYING') continue;
    const step = Math.max(1, Math.round((s.speed * TICK_MS) / 1000 * 1.2));
    s.cursor = Math.min(s.total, s.cursor + step);
    s.progress = s.cursor / s.total;
    s.simTime = new Date(Date.parse(s.simTime ?? new Date().toISOString()) + step * 4000).toISOString();
    if (s.cursor >= s.total) s.state = 'FINISHED';
    mockBus.publish('/topic/events', { batch: makeLiveEvents(s.scenario, step, Date.parse(s.simTime)) });
    if (Math.random() < 0.004 * s.speed) emitAlert(s.scenario, undefined, false);
    if (ticks % 2 === 0) mockBus.publish(`/topic/replay/${s.id}`, { session: s, latencyMs: 8 + Math.round(Math.random() * 20), missedInjected: [] });
  }
  for (let i = pendingInjections.length - 1; i >= 0; i--) {
    const p = pendingInjections[i];
    if (Date.now() < p.dueAt) continue;
    pendingInjections.splice(i, 1);
    const session = state.replays.find((s) => s.id === p.sessionId);
    if (!session) continue;
    const detected = p.inj.techniqueId !== 'T1547.001';
    if (detected) emitAlert(session.scenario, p.inj.targetHostId, true, p.inj.techniqueId);
    const missed = detected ? p.inj.eventUids.slice(0, 2) : p.inj.eventUids;
    mockBus.publish(`/topic/replay/${session.id}`, { session, latencyMs: 15, missedInjected: missed });
  }
  for (const job of state.uploads) {
    if (job.state === 'QUEUED') job.state = 'RUNNING';
    else if (job.state === 'RUNNING' && ticks % 4 === 0) {
      job.processedRows = Math.min(job.validRows, job.processedRows + Math.ceil(job.validRows / 12));
      job.progress = job.processedRows / job.validRows;
      if (job.processedRows >= job.validRows) {
        job.state = 'COMPLETED';
        job.finishedAt = new Date().toISOString();
        state.alerts[job.scenario] = Array.from({ length: 12 }, (_, k) => ({ ...makeAlert('T1', 5000 + k, Date.now() - k * 600_000), scenario: job.scenario }));
      }
    } else continue;
    mockBus.publish(`/topic/uploads/${job.id}`, { ...job });
  }
}

let timer: ReturnType<typeof setInterval> | null = null;

export class MockRealtimeClient implements RealtimeClient {
  private readonly registry = new TopicRegistry();
  private off: (() => void) | null = null;

  start(): void {
    this.registry.setStatus('connecting');
    setTimeout(() => {
      this.off = mockBus.listen((topic, body) => this.registry.dispatch(topic, body));
      this.registry.setStatus('connected');
    }, 400);
    timer ??= setInterval(tick, TICK_MS);
  }

  stop(): void {
    this.off?.();
    this.off = null;
    this.registry.setStatus('idle');
  }

  subscribe(topic: string, handler: MessageHandler): () => void {
    this.registry.add(topic, handler);
    return () => void this.registry.remove(topic, handler);
  }

  onStatusChange(listener: (status: ConnectionStatus) => void): () => void {
    return this.registry.onStatus(listener);
  }

  onReconnected(listener: () => void): () => void {
    return this.registry.onReconnected(listener);
  }
}
