import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { ArrowDown, ArrowUp } from 'lucide-react';
import { Link, useSearchParams } from 'react-router-dom';
import { hostsApi } from '@/api/endpoints';
import type { HostRow } from '@/api/types';
import { DataState } from '@/components/DataState';
import { PageHeader } from '@/components/PageHeader';
import { Pagination } from '@/components/Pagination';
import { SeverityBadge } from '@/components/SeverityBadge';
import { TimeText } from '@/components/TimeText';
import { Card } from '@/components/ui/Card';
import { scopeSearch, useScope } from '@/hooks/useScope';
import { DEFAULT_PAGE_SIZE, PAGE_SIZES, SCENARIO_LABEL } from '@/lib/constants';
import { formatInt } from '@/lib/format';

const COLUMNS: { key: keyof HostRow; label: string; numeric?: boolean }[] = [
  { key: 'hostId', label: 'Host' },
  { key: 'osFamily', label: 'HĐH' },
  { key: 'events', label: 'Sự kiện', numeric: true },
  { key: 'anomalies', label: 'Bất thường', numeric: true },
  { key: 'alerts', label: 'Cảnh báo', numeric: true },
  { key: 'openAlerts', label: 'Đang mở', numeric: true },
  { key: 'maxSeverity', label: 'Mức cao nhất' },
  { key: 'lastSeen', label: 'Lần thấy cuối' },
  { key: 'riskScore', label: 'Điểm rủi ro', numeric: true },
];

function RiskBar({ value }: { value: number }) {
  const v = Math.round(value);
  const color = v >= 90 ? 'bg-sev-critical' : v >= 75 ? 'bg-sev-high' : v >= 50 ? 'bg-sev-medium' : 'bg-sev-low';
  return (
    <span className="flex items-center justify-end gap-2">
      <span className="block h-1.5 w-16 rounded-full bg-border" aria-hidden>
        <span className={`block h-1.5 rounded-full ${color}`} style={{ width: `${Math.min(100, v)}%` }} />
      </span>
      <span className="w-8 text-right font-semibold tabular-nums">{v}</span>
    </span>
  );
}

export default function HostsPage() {
  const { scope } = useScope();
  const [params, setParams] = useSearchParams();
  const page = Number(params.get('page') ?? 0) || 0;
  const sizeParam = Number(params.get('size'));
  const size = (PAGE_SIZES as readonly number[]).includes(sizeParam) ? sizeParam : DEFAULT_PAGE_SIZE;
  const [sortField, sortDir] = (params.get('sort') ?? 'riskScore,desc').split(',');
  const sort = `${sortField},${sortDir === 'asc' ? 'asc' : 'desc'}`;

  const q = useQuery({
    queryKey: ['hosts', scope, page, size, sort],
    queryFn: () => hostsApi.list(scope, page, size, sort),
    placeholderData: keepPreviousData,
  });

  const setParam = (patch: Record<string, string>) =>
    setParams((prev) => {
      const p = new URLSearchParams(prev);
      Object.entries(patch).forEach(([k, v]) => p.set(k, v));
      return p;
    });

  const onSort = (key: string) => setParam({ sort: `${key},${sortField === key && sortDir !== 'asc' ? 'asc' : 'desc'}`, page: '0' });

  return (
    <div className="space-y-4">
      <PageHeader title="Host" description={`${SCENARIO_LABEL[scope.scenario] ?? scope.scenario} · điểm rủi ro = round(100 × max điểm ensemble trong khoảng)`} />
      <Card>
        <DataState
          isLoading={q.isLoading}
          error={q.error}
          onRetry={() => void q.refetch()}
          isEmpty={!!q.data && q.data.content.length === 0}
          emptyTitle="Không có host trong phạm vi này"
          emptyHint="Đổi kịch bản hoặc khoảng thời gian ở thanh trên."
        >
          <div className="overflow-x-auto scrollbar-thin">
            <table className="w-full min-w-[900px] text-sm">
              <thead className="border-b border-border text-left text-xs text-muted">
                <tr>
                  {COLUMNS.map((c) => {
                    const active = sortField === c.key;
                    return (
                      <th
                        key={c.key}
                        className={`px-3 py-2 font-medium ${c.numeric ? 'text-right' : ''}`}
                        aria-sort={active ? (sortDir === 'asc' ? 'ascending' : 'descending') : undefined}
                      >
                        <button type="button" onClick={() => onSort(c.key)} className="inline-flex items-center gap-1 hover:text-fg">
                          {c.label}
                          {active && (sortDir === 'asc' ? <ArrowUp size={12} aria-hidden /> : <ArrowDown size={12} aria-hidden />)}
                        </button>
                      </th>
                    );
                  })}
                </tr>
              </thead>
              <tbody>
                {q.data?.content.map((h) => (
                  <tr key={h.hostId} className="border-b border-border/60 last:border-0 hover:bg-elevated">
                    <td className="px-3 py-2">
                      <Link
                        to={{ pathname: `/hosts/${encodeURIComponent(h.hostId)}`, search: scopeSearch(scope) }}
                        className="font-mono text-xs text-primary hover:underline"
                      >
                        {h.hostId}
                      </Link>
                    </td>
                    <td className="px-3 py-2">{h.osFamily}</td>
                    <td className="px-3 py-2 text-right tabular-nums">{formatInt(h.events)}</td>
                    <td className="px-3 py-2 text-right tabular-nums">{formatInt(h.anomalies)}</td>
                    <td className="px-3 py-2 text-right tabular-nums">{formatInt(h.alerts)}</td>
                    <td className="px-3 py-2 text-right tabular-nums">{formatInt(h.openAlerts)}</td>
                    <td className="px-3 py-2">{h.maxSeverity ? <SeverityBadge severity={h.maxSeverity} /> : <span className="text-muted">—</span>}</td>
                    <td className="px-3 py-2">
                      <TimeText iso={h.lastSeen} />
                    </td>
                    <td className="px-3 py-2">
                      <RiskBar value={h.riskScore} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </DataState>
        {q.data && q.data.totalElements > 0 && (
          <Pagination
            page={q.data.page}
            size={q.data.size}
            totalElements={q.data.totalElements}
            totalPages={q.data.totalPages}
            onPageChange={(p) => setParam({ page: String(p) })}
            onSizeChange={(s) => setParam({ size: String(s), page: '0' })}
          />
        )}
      </Card>
    </div>
  );
}
