import { ChevronDown, ChevronRight } from 'lucide-react';
import { Fragment, useState } from 'react';
import type { EventView } from '@/api/types';
import { ScoreSourceBadge } from '@/components/ScoreSourceBadge';
import { TimeText } from '@/components/TimeText';
import { Badge } from '@/components/ui/Badge';
import { cn } from '@/lib/cn';
import { formatScore } from '@/lib/format';

const DETAIL_FIELDS: (keyof EventView)[] = [
  'event_uid',
  'os_family',
  'log_channel',
  'event_category',
  'event_code',
  'user',
  'process_name',
  'parent_process_name',
  'command_line',
  'target',
  'outcome',
  'num_args',
  'label_source',
  'score_status',
];

function EventDetail({ e }: { e: EventView }) {
  return (
    <div className="space-y-2 p-3">
      <dl className="grid grid-cols-1 gap-x-4 gap-y-1 text-xs sm:grid-cols-2">
        {DETAIL_FIELDS.map((f) => (
          <div key={f} className="flex gap-2">
            <dt className="w-36 shrink-0 text-muted">{f}</dt>
            <dd className="break-all font-mono">{e[f] === null || e[f] === undefined || e[f] === '' ? '—' : String(e[f])}</dd>
          </div>
        ))}
        {e.label !== undefined && e.label !== null && (
          <div className="flex gap-2">
            <dt className="w-36 shrink-0 text-muted">nhãn thật</dt>
            <dd className="font-mono">
              {e.label === 1 ? 'Tấn công' : 'Bình thường'}
              {e.attack_technique ? ` (${e.attack_technique})` : ''}
            </dd>
          </div>
        )}
      </dl>
      <div>
        <div className="mb-1 text-xs text-muted">raw_message (log gốc – hiển thị dạng văn bản)</div>
        <pre className="max-h-48 overflow-auto whitespace-pre-wrap break-all rounded bg-elevated p-2 font-mono text-[11px]">
          {e.raw_message || '—'}
        </pre>
      </div>
    </div>
  );
}

interface EventTableProps {
  events: EventView[];
  highlightUid?: string | null;
  onSelect?: (uid: string) => void;
  selectedUid?: string | null;
}

/** Bảng sự kiện; không bao giờ render HTML từ log (NFR-SEC-003) */
export function EventTable({ events, highlightUid, onSelect, selectedUid }: EventTableProps) {
  const [open, setOpen] = useState<string | null>(null);
  return (
    <div className="overflow-x-auto scrollbar-thin">
      <table className="w-full min-w-[720px] text-xs">
        <thead className="border-b border-border text-left text-muted">
          <tr>
            <th className="w-8 px-2 py-1.5">
              <span className="sr-only">Mở rộng</span>
            </th>
            <th className="px-2 py-1.5 font-medium">Thời gian</th>
            <th className="px-2 py-1.5 font-medium">Mã</th>
            <th className="px-2 py-1.5 font-medium">Tiến trình</th>
            <th className="px-2 py-1.5 font-medium">Dòng lệnh</th>
            <th className="px-2 py-1.5 text-right font-medium">Ensemble</th>
            <th className="px-2 py-1.5 font-medium">Nguồn</th>
          </tr>
        </thead>
        <tbody>
          {events.map((e) => {
            const expanded = open === e.event_uid;
            return (
              <Fragment key={e.event_uid}>
                <tr
                  className={cn(
                    'border-b border-border/60',
                    e.event_uid === highlightUid && 'bg-primary/10 font-medium',
                    e.event_uid === selectedUid && 'outline outline-1 outline-primary/50',
                    e.is_anomaly && 'text-fg',
                  )}
                >
                  <td className="px-2 py-1.5">
                    <button
                      type="button"
                      onClick={() => setOpen(expanded ? null : e.event_uid)}
                      aria-expanded={expanded}
                      aria-label={expanded ? 'Thu gọn sự kiện' : 'Xem chi tiết sự kiện'}
                      className="rounded p-0.5 hover:bg-elevated"
                    >
                      {expanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
                    </button>
                  </td>
                  <td className="px-2 py-1.5">
                    <TimeText iso={e.ts} />
                  </td>
                  <td className="px-2 py-1.5 font-mono">{e.event_code ?? '—'}</td>
                  <td className="px-2 py-1.5 font-mono">
                    {onSelect ? (
                      <button type="button" className="hover:underline" onClick={() => onSelect(e.event_uid)} aria-label={`Chọn sự kiện ${e.process_name ?? e.event_uid}`}>
                        {e.process_name ?? '—'}
                      </button>
                    ) : (
                      (e.process_name ?? '—')
                    )}
                  </td>
                  <td className="max-w-[280px] truncate px-2 py-1.5 font-mono" title={e.command_line ?? ''}>
                    {e.command_line ?? '—'}
                  </td>
                  <td className="px-2 py-1.5 text-right font-mono tabular-nums">
                    {e.ensemble == null ? <span className="text-muted">{e.score_status ?? 'UNSCORED'}</span> : formatScore(e.ensemble)}
                    {e.is_anomaly && (
                      <Badge tone="danger" className="ml-1">
                        BT
                      </Badge>
                    )}
                  </td>
                  <td className="px-2 py-1.5">
                    <ScoreSourceBadge source={e.score_source} />
                  </td>
                </tr>
                {expanded && (
                  <tr className="border-b border-border/60 bg-surface">
                    <td colSpan={7}>
                      <EventDetail e={e} />
                    </td>
                  </tr>
                )}
              </Fragment>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
