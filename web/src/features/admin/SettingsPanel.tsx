import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { toast } from 'sonner';
import { settingsApi } from '@/api/endpoints';
import { DataState } from '@/components/DataState';
import { TimeText } from '@/components/TimeText';
import { Button } from '@/components/ui/Button';
import { Field, Input } from '@/components/ui/Field';

export interface SettingsDraft {
  b1: string;
  b2: string;
  b3: string;
  groupingWindowSeconds: string;
}

/** FR-SET-001: 0 < b1 < b2 < b3 < 1; khoảng gom 10–600 giây */
export function validateSettings(d: SettingsDraft): Partial<Record<keyof SettingsDraft, string>> {
  const errors: Partial<Record<keyof SettingsDraft, string>> = {};
  const [b1, b2, b3, g] = [Number(d.b1), Number(d.b2), Number(d.b3), Number(d.groupingWindowSeconds)];
  if (!(b1 > 0 && b1 < 1)) errors.b1 = 'Phải trong (0, 1)';
  if (!(b2 > 0 && b2 < 1)) errors.b2 = 'Phải trong (0, 1)';
  else if (!(b2 > b1)) errors.b2 = 'Phải lớn hơn b1';
  if (!(b3 > 0 && b3 < 1)) errors.b3 = 'Phải trong (0, 1)';
  else if (!(b3 > b2)) errors.b3 = 'Phải lớn hơn b2';
  if (!Number.isInteger(g) || g < 10 || g > 600) errors.groupingWindowSeconds = 'Số nguyên 10–600';
  return errors;
}

export function SettingsPanel() {
  const queryClient = useQueryClient();
  const q = useQuery({ queryKey: ['settings'], queryFn: settingsApi.get });
  const [draft, setDraft] = useState<SettingsDraft>({ b1: '', b2: '', b3: '', groupingWindowSeconds: '' });
  useEffect(() => {
    if (q.data)
      setDraft({ b1: String(q.data.b1), b2: String(q.data.b2), b3: String(q.data.b3), groupingWindowSeconds: String(q.data.groupingWindowSeconds) });
  }, [q.data]);
  const errors = validateSettings(draft);
  const save = useMutation({
    mutationFn: () =>
      settingsApi.put({ b1: Number(draft.b1), b2: Number(draft.b2), b3: Number(draft.b3), groupingWindowSeconds: Number(draft.groupingWindowSeconds) }),
    onSuccess: (s) => {
      queryClient.setQueryData(['settings'], s);
      toast.success('Đã lưu cài đặt – áp dụng cho cảnh báo tạo sau thời điểm này.');
    },
  });
  const field = (key: keyof SettingsDraft, label: string, hint: string, step: string) => (
    <Field label={label} htmlFor={`set-${key}`} hint={hint} error={errors[key]}>
      <Input
        id={`set-${key}`}
        type="number"
        step={step}
        value={draft[key]}
        onChange={(e) => setDraft((d) => ({ ...d, [key]: e.target.value }))}
        aria-invalid={!!errors[key]}
      />
    </Field>
  );
  return (
    <div className="p-4">
      <DataState isLoading={q.isLoading} error={q.error} onRetry={() => void q.refetch()}>
        <form
          className="max-w-2xl space-y-4"
          onSubmit={(e) => {
            e.preventDefault();
            if (Object.keys(errors).length === 0) save.mutate();
          }}
        >
          <p className="text-sm text-muted">
            Mức độ theo m = (s − τens)/(1 − τens): Thấp nếu m &lt; b1, Trung bình &lt; b2, Cao &lt; b3, Nghiêm trọng ≥ b3. Thay đổi chỉ áp dụng cho
            cảnh báo mới (BR-11).
          </p>
          <div className="grid gap-3 sm:grid-cols-4">
            {field('b1', 'b1 (Thấp → TB)', 'Mặc định 0,25', '0.01')}
            {field('b2', 'b2 (TB → Cao)', 'Mặc định 0,5', '0.01')}
            {field('b3', 'b3 (Cao → Nghiêm trọng)', 'Mặc định 0,75', '0.01')}
            {field('groupingWindowSeconds', 'Khoảng gom (giây)', 'Mặc định 60', '1')}
          </div>
          <div className="flex items-center gap-3">
            <Button type="submit" variant="primary" disabled={Object.keys(errors).length > 0 || save.isPending}>
              {save.isPending ? 'Đang lưu…' : 'Lưu cài đặt'}
            </Button>
            {q.data?.updatedAt && (
              <span className="text-xs text-muted">
                Cập nhật lần cuối <TimeText iso={q.data.updatedAt} /> bởi {q.data.updatedBy ?? '—'}
              </span>
            )}
          </div>
        </form>
      </DataState>
    </div>
  );
}
