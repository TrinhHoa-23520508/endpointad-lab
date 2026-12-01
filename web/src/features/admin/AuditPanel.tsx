import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { Fragment, useState } from 'react';
import { adminApi } from '@/api/endpoints';
import { DataState } from '@/components/DataState';
import { Pagination } from '@/components/Pagination';
import { TimeText } from '@/components/TimeText';
import { Input } from '@/components/ui/Field';
import { DEFAULT_PAGE_SIZE } from '@/lib/constants';

function Json({ value }: { value: unknown }) {
  if (value === null || value === undefined) return <span className="text-muted">—</span>;
  return <pre className="max-h-32 overflow-auto whitespace-pre-wrap break-all rounded bg-elevated p-1.5 font-mono text-[10px]">{JSON.stringify(value, null, 2)}</pre>;
}

export function AuditPanel() {
  const [actor, setActor] = useState('');
  const [action, setAction] = useState('');
  const [page, setPage] = useState(0);
  const [size, setSize] = useState(DEFAULT_PAGE_SIZE);
  const [open, setOpen] = useState<string | null>(null);
  const q = useQuery({
    queryKey: ['audit', actor, action, page, size],
    queryFn: () => adminApi.audit({ actor: actor || undefined, action: action || undefined, page, size }),
    placeholderData: keepPreviousData,
  });
  return (
    <div>
      <div className="flex flex-wrap gap-2 p-3">
        <label htmlFor="au-actor" className="sr-only">
          Người thực hiện
        </label>
        <Input id="au-actor" placeholder="Người thực hiện" value={actor} onChange={(e) => { setActor(e.target.value); setPage(0); }} className="w-48" />
        <label htmlFor="au-action" className="sr-only">
          Hành động
        </label>
        <Input id="au-action" placeholder="Hành động (VD: ALERT_STATUS)" value={action} onChange={(e) => { setAction(e.target.value.toUpperCase()); setPage(0); }} className="w-60" />
        <span className="self-center text-xs text-muted">Nhật ký giữ 30 ngày, không sửa được.</span>
      </div>
      <DataState isLoading={q.isLoading} error={q.error} onRetry={() => void q.refetch()} isEmpty={q.data?.content.length === 0} emptyTitle="Không có bản ghi audit">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[860px] text-xs">
            <thead className="border-y border-border text-left text-muted">
              <tr>
                <th className="px-3 py-2">Thời điểm</th>
                <th className="px-3 py-2">Người</th>
                <th className="px-3 py-2">Hành động</th>
                <th className="px-3 py-2">Đối tượng</th>
                <th className="px-3 py-2">IP</th>
                <th className="px-3 py-2">traceId</th>
                <th className="px-3 py-2">
                  <span className="sr-only">Chi tiết</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {q.data?.content.map((a) => (
                <Fragment key={a.id}>
                  <tr className="border-b border-border/60">
                    <td className="px-3 py-2">
                      <TimeText iso={a.ts} />
                    </td>
                    <td className="px-3 py-2 font-medium">{a.actor}</td>
                    <td className="px-3 py-2 font-mono">{a.action}</td>
                    <td className="px-3 py-2 font-mono">{a.target ?? '—'}</td>
                    <td className="px-3 py-2 font-mono">{a.ip ?? '—'}</td>
                    <td className="px-3 py-2 font-mono">{a.traceId?.slice(0, 12) ?? '—'}</td>
                    <td className="px-3 py-2 text-right">
                      <button type="button" className="text-primary hover:underline" aria-expanded={open === a.id} onClick={() => setOpen(open === a.id ? null : a.id)}>
                        {open === a.id ? 'Ẩn' : 'Trước/sau'}
                      </button>
                    </td>
                  </tr>
                  {open === a.id && (
                    <tr className="border-b border-border/60">
                      <td colSpan={7} className="grid grid-cols-2 gap-3 px-3 py-2">
                        <div>
                          <div className="mb-1 text-muted">Trước</div>
                          <Json value={a.before} />
                        </div>
                        <div>
                          <div className="mb-1 text-muted">Sau</div>
                          <Json value={a.after} />
                        </div>
                      </td>
                    </tr>
                  )}
                </Fragment>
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
          onPageChange={setPage}
          onSizeChange={(s) => {
            setSize(s);
            setPage(0);
          }}
        />
      )}
    </div>
  );
}
