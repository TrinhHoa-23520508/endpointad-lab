import { useQuery } from '@tanstack/react-query';
import { Activity, AlertOctagon, Bell, Radio, ShieldAlert, X } from 'lucide-react';
import { useCallback } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { overviewApi } from '@/api/endpoints';
import type { Overview, Severity } from '@/api/types';
import { DataState } from '@/components/DataState';
import { KpiCard } from '@/components/KpiCard';
import { NaValue } from '@/components/NaValue';
import { PageHeader } from '@/components/PageHeader';
import { TechniqueChip } from '@/components/TechniqueChip';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardBody, CardHeader } from '@/components/ui/Card';
import { Skeleton } from '@/components/ui/Skeleton';
import { AlertTable } from '@/features/alerts/AlertTable';
import { SeverityDonut } from '@/features/overview/SeverityDonut';
import { TimelineChart } from '@/features/overview/TimelineChart';
import { useLiveRefresh } from '@/hooks/useLiveRefresh';
import { scopeSearch, useScope } from '@/hooks/useScope';
import { SCENARIO_LABEL } from '@/lib/constants';
import { formatInt, formatPercent, formatTs } from '@/lib/format';

const LABELED_SCENARIOS = ['T1', 'T2', 'T3'];

function KpiGrid({ data, scenario }: { data: Overview; scenario: string }) {
  const k = data.kpi;
  const labeled = LABELED_SCENARIOS.includes(scenario);
  const metric = (v: number | null | undefined) =>
    labeled && v != null ? formatPercent(v, 2) : <NaValue reason={labeled ? 'NO_DATA' : 'NO_LABEL'} />;
  return (
    <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
      <KpiCard label="Tổng sự kiện" value={formatInt(k.totalEvents)} icon={<Activity size={16} aria-hidden />} sub={`${formatInt(k.hosts)} host`} />
      <KpiCard
        label="Bất thường"
        value={formatInt(k.anomalies)}
        icon={<ShieldAlert size={16} aria-hidden />}
        sub={k.anomalyRate == null ? <NaValue reason="NO_DATA" /> : `${formatPercent(k.anomalyRate, 2)} tổng sự kiện`}
      />
      <KpiCard label="Cảnh báo mở" value={formatInt(k.openAlerts)} icon={<Bell size={16} aria-hidden />} sub="NEW + ACKNOWLEDGED" />
      <KpiCard
        label="Cảnh báo Critical"
        value={<span className="text-[rgb(var(--sev-critical-text))]">{formatInt(k.criticalAlerts)}</span>}
        icon={<AlertOctagon size={16} aria-hidden className="text-sev-critical" />}
        sub="Mức Nghiêm trọng"
      />
      <KpiCard label="Precision (ensemble @ τ)" value={metric(k.precision)} sub="Theo metrics.json" />
      <KpiCard label="Recall (ensemble @ τ)" value={metric(k.recall)} sub="Theo metrics.json" />
    </div>
  );
}

function ScoreSourceStrip({ data }: { data: Overview }) {
  const s = data.kpi.scoreSources;
  return (
    <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
      Nguồn điểm:
      <Badge tone="success">Trực tuyến {formatInt(s.ONLINE)}</Badge>
      <Badge tone="warning">Tính sẵn {formatInt(s.PRECOMPUTED)}</Badge>
      <Badge tone="neutral">Chưa chấm {formatInt(s.UNSCORED)}</Badge>
    </div>
  );
}

export default function OverviewPage() {
  const { scope, setScope } = useScope();
  const navigate = useNavigate();
  const overview = useQuery({ queryKey: ['overview', scope], queryFn: () => overviewApi.overview(scope) });
  const timeline = useQuery({ queryKey: ['timeline', scope], queryFn: () => overviewApi.timeline(scope) });
  const live = useLiveRefresh(scope.scenario, [['overview'], ['timeline']]);

  const onRangeSelect = useCallback((from: string, to: string) => setScope({ from, to }), [setScope]);
  const goAlerts = (extra: Record<string, string>) => navigate({ pathname: '/alerts', search: scopeSearch(scope, extra) });
  const data = overview.data;
  const isEmpty = !!data && data.kpi.totalEvents === 0;

  return (
    <div className="space-y-4">
      <PageHeader
        title="Tổng quan"
        description={`${SCENARIO_LABEL[scope.scenario] ?? scope.scenario}${data?.runId ? ` · run ${data.runId}` : ''}`}
        actions={
          <>
            {(scope.from || scope.to) && (
              <Button size="sm" onClick={() => setScope({ from: null, to: null })}>
                <X size={14} aria-hidden /> Bỏ lọc thời gian ({formatTs(scope.from, false)} → {formatTs(scope.to, false)})
              </Button>
            )}
            <Badge tone={live.eventsReceived > 0 ? 'success' : 'neutral'}>
              <Radio size={12} aria-hidden /> Trực tiếp: {formatInt(live.eventsReceived)} sự kiện · {formatInt(live.alertsReceived)} cảnh báo
            </Badge>
          </>
        }
      />

      <DataState
        isLoading={overview.isLoading}
        error={overview.error}
        onRetry={() => void overview.refetch()}
        isEmpty={isEmpty}
        emptyTitle="Kịch bản chưa có dữ liệu"
        emptyHint={
          <>
            ADMIN cần nạp artifact ở trang <Link to="/admin" className="text-primary underline">Quản trị</Link>; với LIVE hãy chạy Log
            Sender hoặc phiên <Link to="/replay" className="text-primary underline">Phát lại</Link>; với tệp riêng dùng trang Tải lên.
          </>
        }
        skeleton={
          <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
            {Array.from({ length: 6 }, (_, i) => (
              <Skeleton key={i} className="h-24" />
            ))}
          </div>
        }
      >
        {data && (
          <>
            <KpiGrid data={data} scenario={scope.scenario} />
            <ScoreSourceStrip data={data} />
          </>
        )}
      </DataState>

      <Card>
        <CardHeader title="Dòng thời gian" description="Sự kiện, bất thường và cảnh báo theo thời gian (UTC+07:00)" />
        <CardBody>
          <DataState
            isLoading={timeline.isLoading}
            error={timeline.error}
            onRetry={() => void timeline.refetch()}
            isEmpty={!!timeline.data && timeline.data.points.length === 0}
            emptyTitle="Không có điểm dữ liệu trong khoảng này"
            emptyHint="Thử chọn “Toàn bộ thời gian” ở thanh trên."
            skeleton={<Skeleton className="h-[300px] w-full" />}
          >
            {timeline.data && <TimelineChart points={timeline.data.points} bucket={timeline.data.bucket} onRangeSelect={onRangeSelect} />}
          </DataState>
        </CardBody>
      </Card>

      {data && !isEmpty && (
        <div className="grid gap-4 xl:grid-cols-3">
          <Card>
            <CardHeader title="Phân bố mức độ" description="Bấm để mở danh sách cảnh báo đã lọc" />
            <CardBody>
              <SeverityDonut counts={data.severityCounts} onSelect={(s: Severity) => goAlerts({ severity: s })} />
            </CardBody>
          </Card>
          <Card>
            <CardHeader title="Top 5 host rủi ro" description="Điểm rủi ro = round(100 × max ensemble)" />
            <CardBody className="p-0">
              <DataState isLoading={false} error={null} isEmpty={data.topHosts.length === 0} emptyTitle="Chưa có host nào có cảnh báo">
                <ul className="divide-y divide-border">
                  {data.topHosts.map((h) => (
                    <li key={h.hostId}>
                      <Link
                        to={{ pathname: `/hosts/${encodeURIComponent(h.hostId)}`, search: scopeSearch(scope) }}
                        className="flex items-center gap-3 px-4 py-2.5 hover:bg-elevated"
                      >
                        <span className="font-mono text-xs">{h.hostId}</span>
                        <span className="ml-auto text-xs text-muted">{formatInt(h.alerts)} cảnh báo</span>
                        <span className="w-24">
                          <span className="block h-1.5 rounded-full bg-border">
                            <span className="block h-1.5 rounded-full bg-sev-high" style={{ width: `${Math.min(100, h.riskScore)}%` }} />
                          </span>
                        </span>
                        <span className="w-8 text-right font-semibold tabular-nums">{Math.round(h.riskScore)}</span>
                      </Link>
                    </li>
                  ))}
                </ul>
              </DataState>
            </CardBody>
          </Card>
          <Card>
            <CardHeader title="Top 5 technique ATT&CK" description="Bấm mã để mở cảnh báo đã lọc" />
            <CardBody className="p-0">
              <DataState isLoading={false} error={null} isEmpty={data.topTechniques.length === 0} emptyTitle="Chưa gán technique nào">
                <ul className="divide-y divide-border">
                  {data.topTechniques.map((t) => {
                    const max = Math.max(...data.topTechniques.map((x) => x.count), 1);
                    return (
                      <li key={t.techniqueId} className="px-4 py-2.5">
                        <div className="flex items-center gap-2">
                          <TechniqueChip techniqueId={t.techniqueId} name={t.name} />
                          <span className="truncate text-xs">{t.name}</span>
                          <span className="ml-auto tabular-nums">{formatInt(t.count)}</span>
                        </div>
                        <div className="mt-1 flex items-center gap-2">
                          <span className="block h-1.5 flex-1 rounded-full bg-border">
                            <span className="block h-1.5 rounded-full bg-primary" style={{ width: `${(t.count / max) * 100}%` }} />
                          </span>
                          <span className="w-32 truncate text-[11px] text-muted">{t.tactic}</span>
                        </div>
                      </li>
                    );
                  })}
                </ul>
              </DataState>
            </CardBody>
          </Card>
        </div>
      )}

      {data && !isEmpty && (
        <Card>
          <CardHeader
            title="10 cảnh báo mới nhất"
            actions={
              <Link to={{ pathname: '/alerts', search: scopeSearch(scope) }} className="text-xs text-primary hover:underline">
                Xem tất cả →
              </Link>
            }
          />
          <DataState isLoading={false} error={null} isEmpty={data.latestAlerts.length === 0} emptyTitle="Chưa có cảnh báo">
            <AlertTable alerts={data.latestAlerts} onOpen={(id) => goAlerts({ alertId: id })} compact />
          </DataState>
        </Card>
      )}
    </div>
  );
}
