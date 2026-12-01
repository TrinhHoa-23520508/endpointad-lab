import { CalendarClock } from 'lucide-react';
import { useState } from 'react';
import { toast } from 'sonner';
import { Button } from '@/components/ui/Button';
import { Dialog } from '@/components/ui/Dialog';
import { Field, Input, Select } from '@/components/ui/Field';
import { formatTs, isoToVnInput, vnInputToIso } from '@/lib/format';

const PRESETS = [
  { value: 'all', label: 'Toàn bộ thời gian', ms: 0 },
  { value: '1h', label: '1 giờ qua', ms: 3_600_000 },
  { value: '24h', label: '24 giờ qua', ms: 86_400_000 },
  { value: '7d', label: '7 ngày qua', ms: 7 * 86_400_000 },
] as const;

const MAX_RANGE_MS = 90 * 86_400_000;

interface TimeRangeSelectProps {
  from: string | null | undefined;
  to: string | null | undefined;
  onChange: (from: string | null, to: string | null) => void;
}

export function TimeRangeSelect({ from, to, onChange }: TimeRangeSelectProps) {
  const [open, setOpen] = useState(false);
  const [draftFrom, setDraftFrom] = useState('');
  const [draftTo, setDraftTo] = useState('');
  const isCustom = !!(from || to);

  const applyPreset = (value: string) => {
    if (value === 'custom') {
      setDraftFrom(isoToVnInput(from));
      setDraftTo(isoToVnInput(to));
      setOpen(true);
      return;
    }
    const preset = PRESETS.find((p) => p.value === value);
    if (!preset || preset.ms === 0) return onChange(null, null);
    const now = Date.now();
    onChange(new Date(now - preset.ms).toISOString(), new Date(now).toISOString());
  };

  const applyCustom = () => {
    const f = draftFrom ? vnInputToIso(draftFrom) : null;
    const t = draftTo ? vnInputToIso(draftTo) : null;
    if (f && t && Date.parse(f) >= Date.parse(t)) {
      toast.error('Thời điểm bắt đầu phải trước thời điểm kết thúc.');
      return;
    }
    if (f && t && Date.parse(t) - Date.parse(f) > MAX_RANGE_MS) {
      toast.error('Khoảng thời gian tối đa 90 ngày.');
      return;
    }
    onChange(f, t);
    setOpen(false);
  };

  return (
    <div className="flex items-center gap-1">
      <label htmlFor="time-range" className="sr-only">
        Khoảng thời gian
      </label>
      <Select id="time-range" value={isCustom ? 'custom' : 'all'} onChange={(e) => applyPreset(e.target.value)} className="h-8 text-xs">
        {PRESETS.map((p) => (
          <option key={p.value} value={p.value}>
            {p.label}
          </option>
        ))}
        <option value="custom">{isCustom ? `${formatTs(from, false)} → ${formatTs(to, false)}` : 'Tùy chỉnh…'}</option>
      </Select>
      {isCustom && (
        <Button size="sm" variant="ghost" onClick={() => applyPreset('custom')} aria-label="Sửa khoảng thời gian">
          <CalendarClock size={14} />
        </Button>
      )}
      <Dialog
        open={open}
        onOpenChange={setOpen}
        title="Khoảng thời gian tùy chỉnh"
        description="Giờ Việt Nam (UTC+07:00). Tối đa 90 ngày."
        footer={
          <>
            <Button onClick={() => setOpen(false)}>Hủy</Button>
            <Button variant="primary" onClick={applyCustom}>
              Áp dụng
            </Button>
          </>
        }
      >
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Từ" htmlFor="tr-from">
            <Input id="tr-from" type="datetime-local" value={draftFrom} onChange={(e) => setDraftFrom(e.target.value)} />
          </Field>
          <Field label="Đến" htmlFor="tr-to">
            <Input id="tr-to" type="datetime-local" value={draftTo} onChange={(e) => setDraftTo(e.target.value)} />
          </Field>
        </div>
      </Dialog>
    </div>
  );
}
