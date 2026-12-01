import { keepPreviousData, useMutation, useQuery } from '@tanstack/react-query';
import { Download } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { toast } from 'sonner';
import { alertsApi } from '@/api/endpoints';
import { ApiError, describeError } from '@/api/errors';
import type { AlertStatus } from '@/api/types';
import { useHasRole } from '@/auth/AuthContext';
import { DataState } from '@/components/DataState';
import { PageHeader } from '@/components/PageHeader';
import { Pagination } from '@/components/Pagination';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Skeleton } from '@/components/ui/Skeleton';
import { AlertDetailDrawer } from '@/features/alerts/AlertDetailDrawer';
import { AlertFilterBar } from '@/features/alerts/AlertFilterBar';
import { AlertTable } from '@/features/alerts/AlertTable';
import { StatusChangeDialog } from '@/features/alerts/StatusChangeDialog';
import { useAlertFilters } from '@/features/alerts/useAlertFilters';
import { useBatchStatusMutation } from '@/features/alerts/useAlertMutations';
import { useLiveRefresh } from '@/hooks/useLiveRefresh';
import type { AlertSortField } from '@/lib/alertFilters';
import { batchTransitions } from '@/lib/alertStateMachine';
import { BATCH_MAX, SCENARIO_LABEL, STATUS_ACTION_LABEL } from '@/lib/constants';
import { saveResponse } from '@/lib/download';
import { formatInt } from '@/lib/format';

export default function AlertsPage() {
  const { filters, alertId, update, setAlertId, rawParams, replaceParams } = useAlertFilters();
  const canTriage = useHasRole('ANALYST');
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [batchTarget, setBatchTarget] = useState<AlertStatus | null>(null);
  const lastGoodParams = useRef<URLSearchParams | null>(null);

  const filtersKey = JSON.stringify(filters);
  const list = useQuery({
    queryKey: ['alerts', filters],
    queryFn: () => alertsApi.list(filters),
    placeholderData: keepPreviousData,
  });
  useLiveRefresh(filters.scenario, [['alerts']]);

  /** INPUT_INVALID → giữ bộ lọc cũ (FR-ALT-001) */
  useEffect(() => {
    if (list.isSuccess && !list.isPlaceholderData) {
      const p = new URLSearchParams(rawParams);
      p.delete('alertId');
      lastGoodParams.current = p;
    }
  }, [list.isSuccess, list.isPlaceholderData, rawParams]);
  useEffect(() => {
    const err = list.error;
    if (!(err instanceof ApiError) || err.code !== 'INPUT_INVALID') return;
    toast.error(describeError(err));
    if (lastGoodParams.current) {
      const p = new URLSearchParams(lastGoodParams.current);
      if (alertId) p.set('alertId', alertId);
      replaceParams(p);
    }
  }, [list.error]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => setSelected(new Set()), [filtersKey]);

  const rows = list.data?.content ?? [];
  const selectedStatuses = rows.filter((a) => selected.has(a.id)).map((a) => a.status);
  const batchOptions = batchTransitions(selectedStatuses);
  const batch = useBatchStatusMutation(() => {
    setSelected(new Set());
    setBatchTarget(null);
  });

  const exportCsv = useMutation({
    mutationFn: async () => saveResponse(await alertsApi.exportCsv(filters), `alerts_${filters.scenario}.csv`),
    onSuccess: (name) => toast.success(`Đã xuất ${name}`),
  });

  const onSort = (field: AlertSortField) =>
    update({ sort: field, dir: filters.sort === field && filters.dir === 'desc' ? 'asc' : 'desc' });

  const toggle = (id: string) =>
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else if (next.size < BATCH_MAX) next.add(id);
      else toast.warning(`Tối đa ${BATCH_MAX} cảnh báo mỗi lần.`);
      return next;
    });
  const toggleAll = () =>
    setSelected((prev) => (rows.every((a) => prev.has(a.id)) ? new Set() : new Set(rows.slice(0, BATCH_MAX).map((a) => a.id))));

  return (
    <div className="space-y-4">
      <PageHeader
        title="Cảnh báo"
        description={`${SCENARIO_LABEL[filters.scenario] ?? filters.scenario} · ${formatInt(list.data?.totalElements ?? 0)} cảnh báo khớp bộ lọc`}
        actions={
          canTriage && (
            <Button onClick={() => exportCsv.mutate()} disabled={exportCsv.isPending}>
              <Download size={16} aria-hidden /> {exportCsv.isPending ? 'Đang xuất…' : 'Xuất CSV'}
            </Button>
          )
        }
      />
      <Card>
        <AlertFilterBar filters={filters} onChange={(patch) => update(patch)} />
        {canTriage && selected.size > 0 && (
          <div className="flex flex-wrap items-center gap-2 border-b border-border bg-primary/5 px-4 py-2 text-sm" role="region" aria-label="Thao tác hàng loạt">
            <span>Đã chọn {selected.size} cảnh báo</span>
            {batchOptions.length === 0 && <span className="text-xs text-muted">(đều đã đóng – không thể chuyển)</span>}
            {batchOptions.map((s) => (
              <Button key={s} size="sm" variant={s === 'FALSE_POSITIVE' ? 'outline' : 'primary'} onClick={() => setBatchTarget(s)}>
                {STATUS_ACTION_LABEL[s]}
              </Button>
            ))}
            <Button size="sm" variant="ghost" onClick={() => setSelected(new Set())}>
              Bỏ chọn
            </Button>
          </div>
        )}
        <DataState
          isLoading={list.isLoading}
          error={list.data ? null : list.error}
          onRetry={() => void list.refetch()}
          isEmpty={rows.length === 0}
          emptyTitle="Không có cảnh báo khớp bộ lọc"
          emptyHint="Thử bỏ bớt bộ lọc, đổi kịch bản hoặc mở rộng khoảng thời gian."
          skeleton={
            <div className="space-y-2 p-4">
              {Array.from({ length: 8 }, (_, i) => (
                <Skeleton key={i} className="h-8 w-full" />
              ))}
            </div>
          }
        >
          <div className={list.isFetching && list.isPlaceholderData ? 'opacity-60' : undefined}>
            <AlertTable
              alerts={rows}
              onOpen={setAlertId}
              selectedId={alertId}
              selection={canTriage ? { selected, onToggle: toggle, onToggleAll: toggleAll } : undefined}
              sort={{ field: filters.sort, dir: filters.dir, onSort }}
            />
          </div>
        </DataState>
        {list.data && list.data.totalElements > 0 && (
          <Pagination
            page={list.data.page}
            size={list.data.size}
            totalElements={list.data.totalElements}
            totalPages={list.data.totalPages}
            onPageChange={(page) => update({ page })}
            onSizeChange={(size) => update({ size })}
          />
        )}
      </Card>

      <AlertDetailDrawer alertId={alertId} onClose={() => setAlertId(null)} />
      <StatusChangeDialog
        target={batchTarget}
        count={selected.size}
        pending={batch.isPending}
        onCancel={() => setBatchTarget(null)}
        onConfirm={(note) => batchTarget && batch.mutate({ ids: [...selected], status: batchTarget, note })}
      />
    </div>
  );
}
