import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, Download, Power } from 'lucide-react';
import { toast } from 'sonner';
import { adminApi } from '@/api/endpoints';
import type { ImportStatus } from '@/api/types';
import { DataState } from '@/components/DataState';
import { TimeText } from '@/components/TimeText';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardHeader } from '@/components/ui/Card';
import { formatInt } from '@/lib/format';

const STATUS_TONE = { PENDING: 'info', RUNNING: 'warning', SUCCEEDED: 'success', FAILED: 'danger' } as const;
const STATUS_LABEL: Record<ImportStatus, string> = { PENDING: 'Chờ', RUNNING: 'Đang nạp', SUCCEEDED: 'Thành công', FAILED: 'Thất bại' };
const POLL_MS = 2_000;

/** FR-ING-001: nạp artifact (job, idempotent SHA-256) + kích hoạt */
export function ImportsPanel() {
  const queryClient = useQueryClient();
  const available = useQuery({ queryKey: ['admin-available'], queryFn: adminApi.available });
  const imports = useQuery({
    queryKey: ['admin-imports'],
    queryFn: adminApi.imports,
    refetchInterval: (q) => (q.state.data?.some((i) => i.status === 'PENDING' || i.status === 'RUNNING') ? POLL_MS : false),
  });
  const refreshAll = () => {
    void queryClient.invalidateQueries({ queryKey: ['admin-imports'] });
    void queryClient.invalidateQueries({ queryKey: ['admin-available'] });
    void queryClient.invalidateQueries({ queryKey: ['system-status'] });
  };
  const start = useMutation({
    mutationFn: (runId: string) => adminApi.startImport(runId),
    onSuccess: (job) => {
      toast.success(`Đã bắt đầu nạp ${job.runId}.`);
      refreshAll();
    },
  });
  const activate = useMutation({
    mutationFn: (id: string) => adminApi.activate(id),
    onSuccess: (job) => {
      toast.success(`Đã kích hoạt ${job.runId}.`);
      refreshAll();
      void queryClient.invalidateQueries();
    },
  });

  return (
    <div className="grid gap-4 xl:grid-cols-2">
      <Card>
        <CardHeader title="Artifact có sẵn trong /artifacts" description="Quét thư mục artifact (chỉ đọc)" />
        <DataState isLoading={available.isLoading} error={available.error} onRetry={() => void available.refetch()} isEmpty={available.data?.length === 0} emptyTitle="Không tìm thấy artifact" emptyHint="Chạy pipeline (make demo) để sinh artifacts/<run_id>/.">
          <ul className="divide-y divide-border">
            {available.data?.map((a) => (
              <li key={a.runId} className="flex flex-wrap items-center gap-2 px-4 py-2.5 text-sm">
                <div className="min-w-0 flex-1">
                  <div className="font-mono font-medium">{a.runId}</div>
                  <div className="truncate text-[11px] text-muted">
                    {a.path} · hợp đồng {a.contractVersion}
                  </div>
                </div>
                {a.synthetic && <Badge tone="warning">Tổng hợp</Badge>}
                {a.contractVersion !== '1.0' && <Badge tone="danger">Sai phiên bản</Badge>}
                {a.alreadyImported ? (
                  <Badge tone="success">
                    <CheckCircle2 size={12} aria-hidden /> Đã nạp
                  </Badge>
                ) : (
                  <Button size="sm" variant="primary" disabled={start.isPending} onClick={() => start.mutate(a.runId)}>
                    <Download size={14} aria-hidden /> Nạp
                  </Button>
                )}
              </li>
            ))}
          </ul>
        </DataState>
      </Card>
      <Card>
        <CardHeader title="Lịch sử nạp" description="Trạng thái cập nhật mỗi 2 giây khi có job đang chạy" />
        <DataState isLoading={imports.isLoading} error={imports.error} onRetry={() => void imports.refetch()} isEmpty={imports.data?.length === 0} emptyTitle="Chưa nạp artifact nào">
          <ul className="divide-y divide-border">
            {imports.data?.map((i) => (
              <li key={i.id} className="space-y-1 px-4 py-2.5 text-sm">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono font-medium">{i.runId}</span>
                  <Badge tone={STATUS_TONE[i.status]}>{STATUS_LABEL[i.status]}</Badge>
                  {i.active && <Badge tone="success">Đang hoạt động</Badge>}
                  {i.status === 'SUCCEEDED' && !i.active && (
                    <Button size="sm" className="ml-auto" disabled={activate.isPending} onClick={() => activate.mutate(i.id)}>
                      <Power size={14} aria-hidden /> Kích hoạt
                    </Button>
                  )}
                </div>
                <div className="text-[11px] text-muted">
                  SHA-256 <span className="font-mono">{i.sha256.slice(0, 16)}…</span> · bắt đầu <TimeText iso={i.createdAt} />
                  {i.finishedAt && (
                    <>
                      {' '}
                      · xong <TimeText iso={i.finishedAt} />
                    </>
                  )}
                </div>
                {Object.keys(i.counts).length > 0 && (
                  <div className="text-[11px] text-muted">
                    {Object.entries(i.counts)
                      .map(([k, v]) => `${k}: ${formatInt(v)}`)
                      .join(' · ')}
                  </div>
                )}
                {i.error && <p className="text-xs text-danger">{i.error}</p>}
              </li>
            ))}
          </ul>
        </DataState>
      </Card>
    </div>
  );
}
