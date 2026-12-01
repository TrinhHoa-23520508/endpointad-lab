import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Crosshair, PlusCircle, Syringe } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { toast } from 'sonner';
import { replayApi } from '@/api/endpoints';
import type { AlertsMessage, ReplayMessage, ReplaySession, ScoringMode } from '@/api/types';
import { DataState } from '@/components/DataState';
import { PageHeader } from '@/components/PageHeader';
import { SeverityBadge } from '@/components/SeverityBadge';
import { TechniqueChip } from '@/components/TechniqueChip';
import { TimeText } from '@/components/TimeText';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardBody, CardHeader } from '@/components/ui/Card';
import { Field, Select } from '@/components/ui/Field';
import { cn } from '@/lib/cn';
import { EventRateChart } from '@/features/replay/EventRateChart';
import { ReplayControls } from '@/features/replay/ReplayControls';
import { useEventRate } from '@/features/replay/useEventRate';
import { REPLAY_SPEEDS } from '@/lib/constants';
import { canReplay, isReplayActive, REPLAY_STATE_LABEL } from '@/lib/replayStateMachine';
import { useTopic } from '@/realtime/RealtimeContext';
import { scopeSearch, getLastScope } from '@/hooks/useScope';
import { Link } from 'react-router-dom';

const REPLAY_SCENARIOS = ['T1', 'T2', 'T3'] as const;

function CreateSessionForm({ onCreated }: { onCreated: (s: ReplaySession) => void }) {
  const [scenario, setScenario] = useState<string>('T1');
  const [speed, setSpeed] = useState<number>(10);
  const [mode, setMode] = useState<ScoringMode>('ONLINE');
  const create = useMutation({
    mutationFn: () => replayApi.create(scenario, speed, mode),
    onSuccess: (s) => {
      toast.success('Đã tạo phiên phát lại.');
      onCreated(s);
    },
  });
  return (
    <form
      className="grid gap-3 sm:grid-cols-4"
      onSubmit={(e) => {
        e.preventDefault();
        create.mutate();
      }}
    >
      <Field label="Kịch bản (chỉ split test)" htmlFor="rp-scenario">
        <Select id="rp-scenario" value={scenario} onChange={(e) => setScenario(e.target.value)}>
          {REPLAY_SCENARIOS.map((s) => (
            <option key={s} value={s}>
              {s} {s === 'T2' ? '(Linux – không chèn tấn công)' : ''}
            </option>
          ))}
        </Select>
      </Field>
      <Field label="Tốc độ" htmlFor="rp-speed">
        <Select id="rp-speed" value={speed} onChange={(e) => setSpeed(Number(e.target.value))}>
          {REPLAY_SPEEDS.map((v) => (
            <option key={v} value={v}>
              {v}×
            </option>
          ))}
        </Select>
      </Field>
      <Field label="Chế độ chấm điểm" htmlFor="rp-mode">
        <Select id="rp-mode" value={mode} onChange={(e) => setMode(e.target.value as ScoringMode)}>
          <option value="ONLINE">ONLINE (gọi ML Service)</option>
          <option value="PRECOMPUTED">PRECOMPUTED (điểm tính sẵn)</option>
        </Select>
      </Field>
      <div className="flex items-end">
        <Button type="submit" variant="primary" className="w-full" disabled={create.isPending}>
          <PlusCircle size={16} aria-hidden /> {create.isPending ? 'Đang tạo…' : 'Tạo phiên'}
        </Button>
      </div>
    </form>
  );
}

function InjectPanel({ session, missed }: { session: ReplaySession; missed: string[] }) {
  const queryClient = useQueryClient();
  const library = useQuery({ queryKey: ['attack-library'], queryFn: replayApi.library, staleTime: 300_000 });
  const hosts = useQuery({ queryKey: ['replay-hosts', session.scenario], queryFn: () => replayApi.hosts(session.scenario) });
  const [attackId, setAttackId] = useState<string | null>(null);
  const [host, setHost] = useState('');
  useEffect(() => {
    if (!host && hosts.data?.length) setHost(hosts.data[0]);
  }, [hosts.data, host]);
  const inject = useMutation({
    mutationFn: () => replayApi.inject(session.id, attackId!, host),
    onSuccess: (s) => {
      queryClient.setQueryData(['replay-session', s.id], s);
      toast.success('Đã chèn chuỗi tấn công vào phiên.');
    },
  });
  const trackL = session.track !== 'W';
  const allowed = canReplay(session.state, 'inject', session.track);

  return (
    <Card>
      <CardHeader
        title="Thư viện tấn công"
        description="Chuỗi sự kiện cấy (T3), mỗi chuỗi một technique; thời gian dời về thời điểm mô phỏng hiện tại"
      />
      <CardBody className="space-y-3">
        {trackL && (
          <p role="note" className="rounded border border-warning/60 bg-warning/10 px-3 py-2 text-xs">
            Phiên track Linux (T2) không hỗ trợ chèn tấn công (REPLAY_INJECT_UNSUPPORTED). Dùng phiên T1/T3.
          </p>
        )}
        <DataState isLoading={library.isLoading} error={library.error} isEmpty={library.data?.length === 0} emptyTitle="Thư viện tấn công trống">
          <ul className="max-h-72 space-y-1.5 overflow-y-auto pr-1 scrollbar-thin" role="radiogroup" aria-label="Chọn kịch bản tấn công">
            {library.data?.map((a) => (
              <li key={a.attackScenarioId}>
                <button
                  type="button"
                  role="radio"
                  aria-checked={attackId === a.attackScenarioId}
                  onClick={() => setAttackId(a.attackScenarioId)}
                  className={cn(
                    'w-full rounded border p-2 text-left text-xs',
                    attackId === a.attackScenarioId ? 'border-primary bg-primary/10' : 'border-border hover:bg-elevated',
                  )}
                >
                  <div className="flex items-center gap-2">
                    <span className="font-mono font-semibold">{a.techniqueId}</span>
                    <span className="font-medium">{a.name}</span>
                    <span className="ml-auto text-muted">{a.eventCount} sự kiện</span>
                  </div>
                  <div className="mt-0.5 text-muted">
                    {a.tactic} · {a.descriptionVi}
                  </div>
                </button>
              </li>
            ))}
          </ul>
        </DataState>
        <div className="flex flex-wrap items-end gap-2">
          <Field label="Host đích" htmlFor="rp-host" className="min-w-[180px] flex-1">
            <Select id="rp-host" value={host} onChange={(e) => setHost(e.target.value)} disabled={trackL || !hosts.data?.length}>
              {hosts.data?.map((h) => (
                <option key={h} value={h}>
                  {h}
                </option>
              ))}
            </Select>
          </Field>
          <Button variant="danger" disabled={!allowed || !attackId || !host || inject.isPending} onClick={() => inject.mutate()}>
            <Syringe size={16} aria-hidden /> Chèn tấn công
          </Button>
        </div>
        {!trackL && !allowed && <p className="text-[11px] text-muted">Chỉ chèn được khi phiên đang Phát hoặc Tạm dừng.</p>}
        {session.injections.length > 0 && (
          <div>
            <h4 className="mb-1 text-xs font-semibold text-muted">Đã chèn</h4>
            <ul className="space-y-1 text-xs">
              {session.injections.map((inj, i) => {
                const missedCount = inj.eventUids.filter((u) => missed.includes(u)).length;
                return (
                  <li key={i} className="flex flex-wrap items-center gap-2 rounded border border-border p-1.5">
                    <TechniqueChip techniqueId={inj.techniqueId} />
                    <span className="font-mono">{inj.targetHostId}</span>
                    <TimeText iso={inj.simTime} />
                    <span className="text-muted">{inj.eventUids.length} sự kiện</span>
                    {missedCount > 0 && <Badge tone="danger">Bỏ sót {missedCount}</Badge>}
                  </li>
                );
              })}
            </ul>
          </div>
        )}
      </CardBody>
    </Card>
  );
}

export default function ReplayPage() {
  const queryClient = useQueryClient();
  const [params, setParams] = useSearchParams();
  const sessionId = params.get('session');
  const [latency, setLatency] = useState<number | null>(null);
  const [missed, setMissed] = useState<string[]>([]);

  const sessions = useQuery({ queryKey: ['replay-sessions'], queryFn: replayApi.list });
  const session = useQuery({
    queryKey: ['replay-session', sessionId],
    queryFn: () => replayApi.get(sessionId!),
    enabled: !!sessionId,
  });
  const current = session.data ?? null;

  const selectSession = (id: string | null) =>
    setParams((prev) => {
      const p = new URLSearchParams(prev);
      if (id) p.set('session', id);
      else p.delete('session');
      return p;
    });

  useEffect(() => {
    if (!sessionId && sessions.data) {
      const active = sessions.data.find((s) => isReplayActive(s.state));
      if (active) selectSession(active.id);
    }
  }, [sessions.data, sessionId]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    setMissed([]);
    setLatency(null);
  }, [sessionId]);

  useTopic<ReplayMessage>(sessionId ? `/topic/replay/${sessionId}` : null, (msg) => {
    queryClient.setQueryData(['replay-session', msg.session.id], msg.session);
    setLatency(msg.latencyMs);
    if (msg.missedInjected?.length) setMissed((prev) => [...new Set([...prev, ...msg.missedInjected])]);
  });

  useTopic<AlertsMessage>(current ? '/topic/alerts' : null, (msg) => {
    if (msg.type !== 'CREATED' || !current || msg.alert.scenario !== current.scenario) return;
    const a = msg.alert;
    toast(
      <div className="flex flex-col gap-1">
        <div className="flex items-center gap-2">
          <SeverityBadge severity={a.severity} />
          <span className="text-sm font-medium">Cảnh báo mới · {a.hostId}</span>
        </div>
        <span className="text-xs">
          {a.techniques.map((t) => t.techniqueId).join(', ') || 'UNKNOWN'}
          {a.injected ? ' · Tấn công được chèn' : ''}
        </span>
        <Link to={{ pathname: '/alerts', search: scopeSearch({ ...getLastScope(), scenario: a.scenario }, { alertId: a.id }) }} className="text-xs underline">
          Xem chi tiết
        </Link>
      </div>,
    );
  });

  const rate = useEventRate(current?.scenario ?? null, current?.state === 'PLAYING');

  const applySession = (s: ReplaySession) => {
    queryClient.setQueryData(['replay-session', s.id], s);
    void queryClient.invalidateQueries({ queryKey: ['replay-sessions'] });
  };
  const command = useMutation({ mutationFn: (cmd: 'play' | 'pause' | 'stop') => replayApi.command(sessionId!, cmd), onSuccess: applySession });
  const seek = useMutation({ mutationFn: (pct: number) => replayApi.seek(sessionId!, pct), onSuccess: applySession });
  const speed = useMutation({ mutationFn: (v: number) => replayApi.speed(sessionId!, v), onSuccess: applySession });
  const pending = command.isPending || seek.isPending || speed.isPending;

  return (
    <div className="space-y-4">
      <PageHeader title="Phát lại & chèn tấn công" description="Phát lại tập test của artifact đang hoạt động qua luồng chấm điểm thời gian thực" />
      <Card>
        <CardHeader title="Tạo phiên mới" description="Tối đa 1 phiên chạy/người, 2 phiên/hệ thống" />
        <CardBody>
          <CreateSessionForm
            onCreated={(s) => {
              applySession(s);
              selectSession(s.id);
            }}
          />
        </CardBody>
      </Card>

      {sessions.data && sessions.data.length > 0 && (
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="text-muted">Phiên của bạn:</span>
          {sessions.data.map((s) => (
            <Button key={s.id} size="sm" variant={s.id === sessionId ? 'primary' : 'outline'} onClick={() => selectSession(s.id)}>
              {s.scenario} · {REPLAY_STATE_LABEL[s.state]} · {s.id.slice(0, 6)}
            </Button>
          ))}
        </div>
      )}

      {!sessionId ? (
        <Card>
          <CardBody className="py-10 text-center text-sm text-muted">
            <Crosshair className="mx-auto mb-2" aria-hidden />
            Chưa chọn phiên. Tạo phiên mới ở trên để bắt đầu phát lại.
          </CardBody>
        </Card>
      ) : (
        <DataState isLoading={session.isLoading} error={session.error} onRetry={() => void session.refetch()}>
          {current && (
            <div className="grid gap-4 xl:grid-cols-[1fr_420px]">
              <div className="space-y-4">
                <Card>
                  <CardHeader title="Điều khiển" />
                  <CardBody>
                    <ReplayControls
                      session={current}
                      latencyMs={latency}
                      pending={pending}
                      onCommand={(c) => command.mutate(c)}
                      onSeek={(p) => seek.mutate(Math.round(p))}
                      onSpeed={(v) => speed.mutate(v)}
                    />
                  </CardBody>
                </Card>
                <Card>
                  <CardHeader title="Luồng sự kiện trực tiếp" description="Cập nhật mỗi giây; hiển thị 2 phút gần nhất" />
                  <CardBody>
                    <EventRateChart points={rate} />
                  </CardBody>
                </Card>
                {missed.length > 0 && (
                  <Card>
                    <CardHeader title={`Sự kiện chèn bị bỏ sót (${missed.length})`} description="Sự kiện tấn công được chèn nhưng không vượt τens" />
                    <CardBody>
                      <ul className="flex flex-wrap gap-1">
                        {missed.map((u) => (
                          <li key={u}>
                            <Badge tone="danger" className="font-mono">
                              {u.slice(0, 12)}…
                            </Badge>
                          </li>
                        ))}
                      </ul>
                    </CardBody>
                  </Card>
                )}
              </div>
              <InjectPanel session={current} missed={missed} />
            </div>
          )}
        </DataState>
      )}
    </div>
  );
}
