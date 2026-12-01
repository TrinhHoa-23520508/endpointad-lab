import { useQuery } from '@tanstack/react-query';
import { ExternalLink, History } from 'lucide-react';
import { useMemo, useState, type ReactNode } from 'react';
import { alertsApi, eventsApi } from '@/api/endpoints';
import type { AlertDetail, AlertStatus } from '@/api/types';
import { useHasRole } from '@/auth/AuthContext';
import { DataState } from '@/components/DataState';
import { NaValue } from '@/components/NaValue';
import { ScoreSourceBadge } from '@/components/ScoreSourceBadge';
import { SeverityBadge } from '@/components/SeverityBadge';
import { StatusBadge } from '@/components/StatusBadge';
import { TechniqueChip } from '@/components/TechniqueChip';
import { TimeText } from '@/components/TimeText';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Drawer } from '@/components/ui/Dialog';
import { allowedAlertTransitions } from '@/lib/alertStateMachine';
import { CONFIDENCE_LABEL, STATUS_ACTION_LABEL, STATUS_LABEL } from '@/lib/constants';
import { formatScore, mitreUrl } from '@/lib/format';
import { InjectedBadge } from './AlertTable';
import { EventTable } from './EventTable';
import { LlmCard } from './LlmCard';
import { ShapChart } from './ShapChart';
import { StatusChangeDialog } from './StatusChangeDialog';
import { useAlertStatusMutation } from './useAlertMutations';

function Section({ title, children, actions }: { title: string; children: ReactNode; actions?: ReactNode }) {
  return (
    <section className="border-b border-border px-5 py-4">
      <div className="mb-2 flex items-center justify-between gap-2">
        <h3 className="text-sm font-semibold">{title}</h3>
        {actions}
      </div>
      {children}
    </section>
  );
}

function Meta({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-[11px] text-muted">{label}</dt>
      <dd className="mt-0.5 text-sm">{children}</dd>
    </div>
  );
}

function topEventUid(a: AlertDetail): string | null {
  if (a.events.length === 0) return null;
  return [...a.events].sort((x, y) => (y.ensemble ?? -1) - (x.ensemble ?? -1))[0].event_uid;
}

function ModelScoresTable({ alert, eventUid }: { alert: AlertDetail; eventUid: string | null }) {
  const row = alert.modelScores.find((m) => m.eventUid === eventUid) ?? alert.modelScores[0];
  if (!row) return <NaValue reason="UNSCORED" />;
  const entries = Object.entries(row.scores).sort(([a], [b]) => (a === 'ensemble' ? 1 : b === 'ensemble' ? -1 : a.localeCompare(b)));
  return (
    <table className="w-full text-xs">
      <thead className="text-left text-muted">
        <tr>
          <th className="py-1 font-medium">Mô hình</th>
          <th className="py-1 font-medium">Điểm chuẩn hóa</th>
          <th className="w-16 py-1 text-right font-medium">Giá trị</th>
        </tr>
      </thead>
      <tbody>
        {entries.map(([model, score]) => (
          <tr key={model} className={model === 'ensemble' ? 'font-semibold' : ''}>
            <td className="py-1 font-mono">{model}</td>
            <td className="py-1 pr-3">
              {score == null ? (
                <NaValue reason="NOT_APPLICABLE" />
              ) : (
                <span className="relative block h-2 rounded-full bg-border" aria-hidden>
                  <span
                    className={`absolute inset-y-0 left-0 rounded-full ${score >= alert.tauEns ? 'bg-sev-critical' : 'bg-primary'}`}
                    style={{ width: `${score * 100}%` }}
                  />
                  <span className="absolute -top-0.5 h-3 w-0.5 bg-fg" style={{ left: `${alert.tauEns * 100}%` }} title={`τens = ${alert.tauEns}`} />
                </span>
              )}
            </td>
            <td className="py-1 text-right font-mono tabular-nums">{score == null ? '—' : formatScore(score)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function ContextEvents({ uid }: { uid: string }) {
  const ctx = useQuery({ queryKey: ['event-context', uid], queryFn: () => eventsApi.context(uid) });
  const events = ctx.data ? [...ctx.data.before, ctx.data.event, ...ctx.data.after] : [];
  return (
    <DataState isLoading={ctx.isLoading} error={ctx.error} onRetry={() => void ctx.refetch()} isEmpty={!!ctx.data && events.length === 0}>
      <EventTable events={events} highlightUid={uid} />
    </DataState>
  );
}

function AlertDetailBody({ alert }: { alert: AlertDetail }) {
  const canTriage = useHasRole('ANALYST');
  const [target, setTarget] = useState<AlertStatus | null>(null);
  const [selectedUid, setSelectedUid] = useState<string | null>(() => topEventUid(alert));
  const mutation = useAlertStatusMutation();
  const transitions = allowedAlertTransitions(alert.status);
  const injected = alert.injected || alert.events.some((e) => e.label_source?.startsWith('injected'));

  return (
    <>
      <div className="border-b border-border bg-surface px-5 py-4">
        <div className="flex flex-wrap items-center gap-2">
          <SeverityBadge severity={alert.severity} />
          <StatusBadge status={alert.status} />
          {injected && <InjectedBadge />}
          <ScoreSourceBadge source={alert.scoreSource} />
        </div>
        <dl className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Meta label="Host">
            <span className="font-mono">{alert.hostId}</span>
          </Meta>
          <Meta label="Điểm cao nhất (τens)">
            <span className="font-mono">
              {formatScore(alert.maxScore)} ({formatScore(alert.tauEns, 2)})
            </span>
          </Meta>
          <Meta label="Bắt đầu">
            <TimeText iso={alert.firstTs} />
          </Meta>
          <Meta label="Kết thúc">
            <TimeText iso={alert.lastTs} />
          </Meta>
          <Meta label="Số sự kiện">{alert.eventCount}</Meta>
          <Meta label="Kịch bản">{alert.scenario}</Meta>
          <Meta label="Mô hình đóng góp lớn nhất">{alert.topModel ?? '—'}</Meta>
          <Meta label="Ghi chú">{alert.note ?? '—'}</Meta>
        </dl>
        {canTriage && (
          <div className="mt-4 flex flex-wrap items-center gap-2">
            {transitions.length === 0 && (
              <span className="text-xs text-muted">Cảnh báo đã đóng ({STATUS_LABEL[alert.status]}) – không thể chuyển trạng thái.</span>
            )}
            {transitions.map((s) => (
              <Button key={s} size="sm" variant={s === 'FALSE_POSITIVE' ? 'outline' : 'primary'} onClick={() => setTarget(s)}>
                {STATUS_ACTION_LABEL[s]}
              </Button>
            ))}
          </div>
        )}
      </div>

      <Section title={`Sự kiện thành phần (${alert.events.length})`}>
        <EventTable events={alert.events} onSelect={setSelectedUid} selectedUid={selectedUid} />
      </Section>

      <div className="grid border-b border-border lg:grid-cols-2">
        <section className="border-b border-border px-5 py-4 lg:border-b-0 lg:border-r">
          <h3 className="mb-2 text-sm font-semibold">SHAP top-5</h3>
          {alert.explanationStatus === 'N/A' || alert.shapTop5.length === 0 ? (
            <p className="text-sm">
              <NaValue reason="NO_EXPLAINER" /> <span className="text-xs text-muted">Không có giải thích SHAP cho track/sự kiện này.</span>
            </p>
          ) : (
            <ShapChart items={alert.shapTop5} />
          )}
        </section>
        <section className="px-5 py-4">
          <LlmCard alert={alert} />
        </section>
      </div>

      <div className="grid lg:grid-cols-2">
        <Section title="Điểm từng mô hình">
          <p className="mb-2 text-[11px] text-muted">Sự kiện đang chọn: <span className="font-mono">{selectedUid ?? '—'}</span>. Vạch dọc = τens.</p>
          <ModelScoresTable alert={alert} eventUid={selectedUid} />
        </Section>
        <Section title="Technique ATT&CK ứng viên">
          {alert.techniques.length === 0 ? (
            <p className="text-sm text-muted">UNKNOWN – không khớp nhãn cấy, nhãn gốc hay luật đã duyệt.</p>
          ) : (
            <ul className="space-y-2">
              {alert.techniques.map((t) => (
                <li key={t.techniqueId} className="rounded border border-border p-2 text-sm">
                  <div className="flex flex-wrap items-center gap-2">
                    <TechniqueChip techniqueId={t.techniqueId} name={t.name} />
                    <span className="font-medium">{t.name}</span>
                    <Badge tone={t.confidence === 'HIGH' ? 'danger' : t.confidence === 'MEDIUM' ? 'warning' : 'neutral'}>
                      Tin cậy: {CONFIDENCE_LABEL[t.confidence] ?? t.confidence}
                    </Badge>
                  </div>
                  <div className="mt-1 flex flex-wrap items-center gap-3 text-xs text-muted">
                    <span>Tactic: {t.tactic}</span>
                    <span>Nguồn: {t.source}</span>
                    <a href={t.url ?? mitreUrl(t.techniqueId)} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-primary hover:underline">
                      MITRE ATT&CK <ExternalLink size={11} aria-hidden />
                    </a>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Section>
      </div>

      {selectedUid && (
        <Section title="Ngữ cảnh ±10 sự kiện cùng host">
          <ContextEvents uid={selectedUid} />
        </Section>
      )}

      <Section title="Lịch sử xử lý">
        {alert.history.length === 0 ? (
          <p className="text-sm text-muted">Chưa có thay đổi trạng thái.</p>
        ) : (
          <ol className="space-y-2">
            {alert.history.map((h, i) => (
              <li key={i} className="flex gap-2 text-sm">
                <History size={14} className="mt-0.5 shrink-0 text-muted" aria-hidden />
                <div>
                  <div>
                    <span className="font-medium">{h.actor}</span>: {h.from ? STATUS_LABEL[h.from] : '(mới)'} → {STATUS_LABEL[h.to]}{' '}
                    <span className="text-xs text-muted">
                      · <TimeText iso={h.ts} />
                    </span>
                  </div>
                  {h.note && <p className="text-xs text-muted">“{h.note}”</p>}
                </div>
              </li>
            ))}
          </ol>
        )}
      </Section>

      <StatusChangeDialog
        target={target}
        count={1}
        pending={mutation.isPending}
        onCancel={() => setTarget(null)}
        onConfirm={(note) => {
          if (!target) return;
          mutation.mutate({ id: alert.id, status: target, note }, { onSuccess: () => setTarget(null) });
        }}
      />
    </>
  );
}

/** FR-ALT-002: drawer chi tiết cảnh báo mở theo ?alertId= */
export function AlertDetailDrawer({ alertId, onClose }: { alertId: string | null; onClose: () => void }) {
  const detail = useQuery({
    queryKey: ['alert', alertId],
    queryFn: () => alertsApi.detail(alertId!),
    enabled: !!alertId,
  });
  const title = useMemo(() => (detail.data ? `Cảnh báo trên ${detail.data.hostId}` : 'Chi tiết cảnh báo'), [detail.data]);
  return (
    <Drawer open={!!alertId} onOpenChange={(o) => !o && onClose()} title={title} description={alertId ? `ID: ${alertId}` : undefined}>
      <div className="p-0">
        {detail.isLoading || detail.error ? (
          <div className="p-5">
            <DataState isLoading={detail.isLoading} error={detail.error} onRetry={() => void detail.refetch()}>
              {null}
            </DataState>
          </div>
        ) : (
          detail.data && <AlertDetailBody key={detail.data.id} alert={detail.data} />
        )}
      </div>
    </Drawer>
  );
}
