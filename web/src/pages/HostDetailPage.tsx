import { useQuery } from '@tanstack/react-query';
import { ArrowLeft } from 'lucide-react';
import { useMemo } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { hostsApi } from '@/api/endpoints';
import type { HostTimeline, Severity } from '@/api/types';
import { axisStyle, EChart, useChartTheme } from '@/components/charts/EChart';
import { DataState } from '@/components/DataState';
import { PageHeader } from '@/components/PageHeader';
import { Card, CardBody, CardHeader } from '@/components/ui/Card';
import { Skeleton } from '@/components/ui/Skeleton';
import { AlertTable } from '@/features/alerts/AlertTable';
import { scopeSearch, useScope } from '@/hooks/useScope';
import { SEVERITY_LABEL } from '@/lib/constants';
import { formatAxisTime, formatInt, formatScore, formatTs } from '@/lib/format';

/** Dự phòng khi API chưa trả severity cho từng điểm: tô màu theo b mặc định (mức độ chính thức đến từ API) */
function severityOf(score: number, tau: number): Severity | null {
  if (score < tau) return null;
  const m = (score - tau) / (1 - tau || 1);
  return m < 0.25 ? 'LOW' : m < 0.5 ? 'MEDIUM' : m < 0.75 ? 'HIGH' : 'CRITICAL';
}

function HostScatter({ data }: { data: HostTimeline }) {
  const t = useChartTheme();
  const tau = data.tau ?? null;
  const option = useMemo(() => {
    const ax = axisStyle(t);
    const normal = data.points.filter((p) => !p.isAnomaly);
    const groups: Record<Severity, typeof data.points> = { LOW: [], MEDIUM: [], HIGH: [], CRITICAL: [] };
    data.points
      .filter((p) => p.isAnomaly)
      .forEach((p) => groups[p.severity ?? (tau != null ? severityOf(p.ensemble, tau) : null) ?? 'LOW'].push(p));
    const toData = (pts: typeof data.points) => pts.map((p) => [Date.parse(p.ts), p.ensemble, p.eventCode, p.processName ?? '—']);
    const tooltipFormatter = (p: { value: [number, number, string, string]; seriesName: string }) =>
      `${formatTs(new Date(p.value[0]).toISOString())}<br/>Ensemble: <b>${formatScore(p.value[1])}</b><br/>Mã sự kiện: ${p.value[2]}<br/>Tiến trình: ${p.value[3]}<br/>${p.seriesName}`;
    return {
      grid: { left: 48, right: 24, top: 36, bottom: 56 },
      legend: { top: 4, left: 0 },
      tooltip: { trigger: 'item', formatter: tooltipFormatter },
      dataZoom: [{ type: 'inside' }, { type: 'slider', height: 16, bottom: 10, borderColor: t.axis }],
      xAxis: { type: 'time', ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => formatAxisTime(v) }, splitLine: { show: false } },
      yAxis: { type: 'value', min: 0, max: 1, name: 'Ensemble', ...ax },
      series: [
        {
          name: 'Bình thường',
          type: 'scatter',
          symbolSize: 5,
          large: true,
          itemStyle: { color: t.muted, opacity: 0.45 },
          data: toData(normal),
          markLine:
            tau != null
              ? {
                  symbol: 'none',
                  silent: true,
                  lineStyle: { color: t.bad, type: 'dashed', width: 1.5 },
                  label: { formatter: `τens = ${tau.toFixed(3)}`, color: t.text, position: 'insideEndTop' },
                  data: [{ yAxis: tau }],
                }
              : undefined,
        },
        ...(['LOW', 'MEDIUM', 'HIGH', 'CRITICAL'] as Severity[]).map((s) => ({
          name: `Bất thường – ${SEVERITY_LABEL[s]}`,
          type: 'scatter',
          symbolSize: 9,
          itemStyle: { color: t.severity[s], borderColor: t.surface, borderWidth: 1 },
          data: toData(groups[s]),
        })),
      ],
    };
  }, [data, t, tau]);
  return <EChart option={option} height={340} ariaLabel={`Biểu đồ phân tán điểm ensemble theo thời gian của host ${data.hostId}`} />;
}

export default function HostDetailPage() {
  const { hostId = '' } = useParams();
  const { scope } = useScope();
  const navigate = useNavigate();
  const q = useQuery({ queryKey: ['host-timeline', hostId, scope], queryFn: () => hostsApi.timeline(hostId, scope) });
  const anomalies = q.data?.points.filter((p) => p.isAnomaly).length ?? 0;

  return (
    <div className="space-y-4">
      <Link to={{ pathname: '/hosts', search: scopeSearch(scope) }} className="inline-flex items-center gap-1 text-xs text-primary hover:underline">
        <ArrowLeft size={14} aria-hidden /> Danh sách host
      </Link>
      <PageHeader
        title={`Host ${hostId}`}
        description={q.data ? `${formatInt(q.data.points.length)} điểm · ${formatInt(anomalies)} bất thường · ${q.data.alerts.length} cảnh báo` : undefined}
      />
      <Card>
        <CardHeader title="Điểm ensemble theo thời gian" description="Tối đa 5.000 điểm; mọi điểm bất thường luôn được giữ. Vạch đỏ đứt = ngưỡng τens." />
        <CardBody>
          <DataState
            isLoading={q.isLoading}
            error={q.error}
            onRetry={() => void q.refetch()}
            isEmpty={!!q.data && q.data.points.length === 0}
            emptyTitle="Host không có sự kiện trong phạm vi này"
            skeleton={<Skeleton className="h-[340px] w-full" />}
          >
            {q.data && <HostScatter data={q.data} />}
          </DataState>
        </CardBody>
      </Card>
      {q.data && (
        <Card>
          <CardHeader title={`Cảnh báo của host (${q.data.alerts.length})`} />
          <DataState isLoading={false} error={null} isEmpty={q.data.alerts.length === 0} emptyTitle="Host chưa có cảnh báo">
            <AlertTable
              alerts={q.data.alerts}
              onOpen={(id) => navigate({ pathname: '/alerts', search: scopeSearch(scope, { host: hostId, alertId: id }) })}
            />
          </DataState>
        </Card>
      )}
    </div>
  );
}
