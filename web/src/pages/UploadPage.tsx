import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { FileUp, Trash2, UploadCloud } from 'lucide-react';
import { useRef, useState, type DragEvent } from 'react';
import { Link } from 'react-router-dom';
import { toast } from 'sonner';
import { uploadsApi } from '@/api/endpoints';
import type { Track, UploadJob, UploadState } from '@/api/types';
import { DataState } from '@/components/DataState';
import { PageHeader } from '@/components/PageHeader';
import { TimeText } from '@/components/TimeText';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardBody, CardHeader } from '@/components/ui/Card';
import { Dialog } from '@/components/ui/Dialog';
import { Field, Select } from '@/components/ui/Field';
import { scopeSearch } from '@/hooks/useScope';
import { cn } from '@/lib/cn';
import { UPLOAD_MAX_BYTES } from '@/lib/constants';
import { formatBytes, formatInt, formatPercent } from '@/lib/format';
import { useTopic } from '@/realtime/RealtimeContext';

const STATE_LABEL: Record<UploadState, string> = {
  VALIDATING: 'Đang kiểm tra',
  QUEUED: 'Chờ xử lý',
  RUNNING: 'Đang chấm điểm',
  COMPLETED: 'Hoàn tất',
  FAILED: 'Thất bại',
  REJECTED: 'Bị từ chối',
};
const STATE_TONE = { VALIDATING: 'info', QUEUED: 'info', RUNNING: 'warning', COMPLETED: 'success', FAILED: 'danger', REJECTED: 'danger' } as const;
const DELETABLE: UploadState[] = ['COMPLETED', 'FAILED', 'REJECTED'];
const ACTIVE: UploadState[] = ['VALIDATING', 'QUEUED', 'RUNNING'];

/** Theo dõi tiến độ job qua /topic/uploads/{id} (component vô hình) */
function JobWatcher({ id }: { id: string }) {
  const queryClient = useQueryClient();
  useTopic<UploadJob>(`/topic/uploads/${id}`, (job) => {
    queryClient.setQueryData<UploadJob[]>(['uploads'], (old) => old?.map((j) => (j.id === job.id ? job : j)));
  });
  return null;
}

function JobRow({ job, onDelete, onShowErrors }: { job: UploadJob; onDelete: () => void; onShowErrors: () => void }) {
  return (
    <tr className="border-b border-border/60">
      <td className="px-3 py-2">
        <div className="font-medium">{job.fileName}</div>
        <div className="font-mono text-[11px] text-muted">{job.scenario}</div>
      </td>
      <td className="px-3 py-2">{job.track}</td>
      <td className="px-3 py-2">
        <Badge tone={STATE_TONE[job.state]}>{STATE_LABEL[job.state]}</Badge>
        {job.reason && <div className="mt-1 text-[11px] text-muted">{job.reason}</div>}
      </td>
      <td className="w-48 px-3 py-2">
        <div className="h-1.5 rounded-full bg-border" role="progressbar" aria-valuenow={Math.round(job.progress * 100)} aria-valuemin={0} aria-valuemax={100} aria-label={`Tiến độ ${job.fileName}`}>
          <div className={cn('h-1.5 rounded-full', job.state === 'FAILED' || job.state === 'REJECTED' ? 'bg-danger' : 'bg-primary')} style={{ width: `${job.progress * 100}%` }} />
        </div>
        <div className="mt-1 text-[11px] text-muted">
          {formatPercent(job.progress, 0)} · {formatInt(job.processedRows)}/{formatInt(job.validRows)} dòng
        </div>
      </td>
      <td className="px-3 py-2 text-right text-xs tabular-nums">
        {formatInt(job.validRows)} / {formatInt(job.totalRows)}
        {job.invalidRows > 0 && (
          <button type="button" onClick={onShowErrors} className="block w-full text-right text-danger hover:underline">
            {formatInt(job.invalidRows)} dòng lỗi
          </button>
        )}
      </td>
      <td className="px-3 py-2 text-xs">
        <TimeText iso={job.createdAt} />
      </td>
      <td className="px-3 py-2">
        <div className="flex items-center justify-end gap-1">
          {(job.state === 'COMPLETED' || job.state === 'FAILED') && (
            <Link to={{ pathname: '/', search: scopeSearch({ scenario: job.scenario }) }} className="text-xs text-primary hover:underline">
              Xem kết quả
            </Link>
          )}
          <Button size="icon" variant="ghost" disabled={!DELETABLE.includes(job.state)} onClick={onDelete} aria-label={`Xóa job ${job.fileName}`}>
            <Trash2 size={15} />
          </Button>
        </div>
      </td>
    </tr>
  );
}

export default function UploadPage() {
  const queryClient = useQueryClient();
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [track, setTrack] = useState<Track>('W');
  const [dragOver, setDragOver] = useState(false);
  const [errorsJob, setErrorsJob] = useState<UploadJob | null>(null);
  const [deleteJob, setDeleteJob] = useState<UploadJob | null>(null);

  const jobs = useQuery({
    queryKey: ['uploads'],
    queryFn: uploadsApi.list,
    refetchInterval: (q) => (q.state.data?.some((j) => ACTIVE.includes(j.state)) ? 5_000 : false),
  });

  const upload = useMutation({
    mutationFn: () => uploadsApi.create(file!, track),
    onSuccess: (job) => {
      toast.success(`Đã tải lên ${job.fileName}.`);
      setFile(null);
      queryClient.setQueryData<UploadJob[]>(['uploads'], (old) => [job, ...(old ?? [])]);
      if (job.state === 'REJECTED' || job.errors.length) setErrorsJob(job);
    },
    /** Thiếu cột / quá lớn: API vẫn tạo job REJECTED kèm lỗi 422/413 → tải lại danh sách để xem lý do */
    onError: () => void queryClient.invalidateQueries({ queryKey: ['uploads'] }),
  });
  const remove = useMutation({
    mutationFn: (id: string) => uploadsApi.remove(id),
    onSuccess: () => {
      toast.success('Đã xóa job và dữ liệu kịch bản.');
      setDeleteJob(null);
      void queryClient.invalidateQueries({ queryKey: ['uploads'] });
    },
  });

  const pick = (f: File | undefined) => {
    if (!f) return;
    if (!f.name.toLowerCase().endsWith('.csv')) return toast.error('Chỉ nhận tệp .csv (UTF-8, dấu phẩy).');
    if (f.size > UPLOAD_MAX_BYTES) return toast.error('Tệp vượt 50 MiB. Hãy chia nhỏ tệp.');
    setFile(f);
  };
  const onDrop = (e: DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    pick(e.dataTransfer.files[0]);
  };

  return (
    <div className="space-y-4">
      <PageHeader title="Tải lên log" description="Phân tích tệp CSV riêng; kết quả là kịch bản UPLOAD-<jobId>, tự xóa sau 7 ngày" />
      <Card>
        <CardHeader title="Tệp mới" description="Bắt buộc: ts, host_id, os_family, log_channel, event_code. ≤ 50 MiB, ≤ 200.000 dòng; > 20% dòng lỗi → bị từ chối." />
        <CardBody className="space-y-3">
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragOver(true);
            }}
            onDragLeave={() => setDragOver(false)}
            onDrop={onDrop}
            className={cn(
              'flex flex-col items-center justify-center gap-2 rounded-lg border-2 border-dashed p-8 text-center transition-colors',
              dragOver ? 'border-primary bg-primary/10' : 'border-border',
            )}
          >
            <UploadCloud size={32} className="text-muted" aria-hidden />
            <p className="text-sm">Kéo thả tệp CSV vào đây hoặc</p>
            <Button onClick={() => inputRef.current?.click()}>
              <FileUp size={16} aria-hidden /> Chọn tệp
            </Button>
            <input
              ref={inputRef}
              type="file"
              accept=".csv,text/csv"
              className="sr-only"
              aria-label="Chọn tệp CSV"
              onChange={(e) => {
                pick(e.target.files?.[0]);
                e.target.value = '';
              }}
            />
            {file && (
              <p className="text-sm font-medium">
                {file.name} <span className="text-muted">({formatBytes(file.size)})</span>
              </p>
            )}
          </div>
          <div className="flex flex-wrap items-end gap-3">
            <Field label="Track" htmlFor="up-track">
              <Select id="up-track" value={track} onChange={(e) => setTrack(e.target.value as Track)}>
                <option value="W">W – Windows (Sysmon)</option>
                <option value="L">L – Linux (eBPF)</option>
              </Select>
            </Field>
            <Button variant="primary" disabled={!file || upload.isPending} onClick={() => upload.mutate()}>
              {upload.isPending ? 'Đang tải lên…' : 'Tải lên & phân tích'}
            </Button>
          </div>
        </CardBody>
      </Card>

      <Card>
        <CardHeader title="Danh sách job" description="Tiến độ cập nhật trực tiếp (≥ mỗi 2 giây khi chạy)" />
        <DataState isLoading={jobs.isLoading} error={jobs.error} onRetry={() => void jobs.refetch()} isEmpty={jobs.data?.length === 0} emptyTitle="Chưa có job nào" emptyHint="Tải lên một tệp CSV để bắt đầu.">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[860px] text-sm">
              <thead className="border-b border-border text-left text-xs text-muted">
                <tr>
                  <th className="px-3 py-2">Tệp / kịch bản</th>
                  <th className="px-3 py-2">Track</th>
                  <th className="px-3 py-2">Trạng thái</th>
                  <th className="px-3 py-2">Tiến độ</th>
                  <th className="px-3 py-2 text-right">Hợp lệ / tổng</th>
                  <th className="px-3 py-2">Tạo lúc</th>
                  <th className="px-3 py-2">
                    <span className="sr-only">Thao tác</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {jobs.data?.map((j) => (
                  <JobRow key={j.id} job={j} onDelete={() => setDeleteJob(j)} onShowErrors={() => setErrorsJob(j)} />
                ))}
              </tbody>
            </table>
          </div>
        </DataState>
      </Card>
      {jobs.data?.filter((j) => ACTIVE.includes(j.state)).map((j) => <JobWatcher key={j.id} id={j.id} />)}

      <Dialog
        open={!!errorsJob}
        onOpenChange={(o) => !o && setErrorsJob(null)}
        title={`Lỗi theo dòng – ${errorsJob?.fileName ?? ''}`}
        description="Tối đa 100 dòng lỗi đầu tiên"
        className="w-[min(720px,calc(100vw-32px))]"
      >
        {errorsJob && (
          <div className="space-y-3 text-sm">
            {errorsJob.reason && <p className="rounded border border-danger/50 bg-danger/10 px-3 py-2">{errorsJob.reason}</p>}
            {errorsJob.unknownColumns.length > 0 && (
              <p className="text-xs text-muted">Cột không nhận diện (bỏ qua): {errorsJob.unknownColumns.join(', ')}</p>
            )}
            <table className="w-full text-xs">
              <thead className="text-left text-muted">
                <tr>
                  <th className="py-1">Dòng</th>
                  <th className="py-1">Cột</th>
                  <th className="py-1">Lý do</th>
                </tr>
              </thead>
              <tbody>
                {errorsJob.errors.map((e, i) => (
                  <tr key={i} className="border-t border-border/60">
                    <td className="py-1 font-mono">{e.row}</td>
                    <td className="py-1 font-mono">{e.field}</td>
                    <td className="py-1">{e.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Dialog>
      <Dialog
        open={!!deleteJob}
        onOpenChange={(o) => !o && setDeleteJob(null)}
        title="Xóa job?"
        description={`Toàn bộ sự kiện, điểm và cảnh báo của ${deleteJob?.scenario ?? ''} sẽ bị xóa.`}
        footer={
          <>
            <Button onClick={() => setDeleteJob(null)}>Hủy</Button>
            <Button variant="danger" disabled={remove.isPending} onClick={() => deleteJob && remove.mutate(deleteJob.id)}>
              Xóa
            </Button>
          </>
        }
      >
        <p className="text-sm">Tệp: {deleteJob?.fileName}</p>
      </Dialog>
    </div>
  );
}
