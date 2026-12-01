import { ArrowDown, ArrowUp, Syringe } from 'lucide-react';
import type { AlertSummary } from '@/api/types';
import { ScoreSourceBadge } from '@/components/ScoreSourceBadge';
import { SeverityBadge } from '@/components/SeverityBadge';
import { StatusBadge } from '@/components/StatusBadge';
import { TechniqueChip } from '@/components/TechniqueChip';
import { TimeText } from '@/components/TimeText';
import { Badge } from '@/components/ui/Badge';
import type { AlertSortField, SortDir } from '@/lib/alertFilters';
import { cn } from '@/lib/cn';
import { formatScore } from '@/lib/format';

interface SortState {
  field: AlertSortField;
  dir: SortDir;
  onSort: (field: AlertSortField) => void;
}

interface AlertTableProps {
  alerts: AlertSummary[];
  onOpen: (id: string) => void;
  selectedId?: string | null;
  selection?: { selected: Set<string>; onToggle: (id: string) => void; onToggleAll: () => void };
  sort?: SortState;
  compact?: boolean;
}

function SortHeader({ label, field, sort }: { label: string; field: AlertSortField; sort?: SortState }) {
  if (!sort) return <>{label}</>;
  const active = sort.field === field;
  const ariaSort = active ? (sort.dir === 'asc' ? 'ascending' : 'descending') : 'none';
  return (
    <button
      type="button"
      onClick={() => sort.onSort(field)}
      className="inline-flex items-center gap-1 hover:text-fg"
      aria-label={`Sắp xếp theo ${label}`}
      data-sort={ariaSort}
    >
      {label}
      {active && (sort.dir === 'asc' ? <ArrowUp size={12} aria-hidden /> : <ArrowDown size={12} aria-hidden />)}
    </button>
  );
}

export function InjectedBadge() {
  return (
    <Badge tone="warning">
      <Syringe size={11} aria-hidden />
      Tấn công được chèn
    </Badge>
  );
}

/** Bảng cảnh báo: thời gian, host, mức độ (màu + chữ), điểm, số sự kiện, technique, trạng thái, nguồn điểm */
export function AlertTable({ alerts, onOpen, selectedId, selection, sort, compact }: AlertTableProps) {
  const allSelected = !!selection && alerts.length > 0 && alerts.every((a) => selection.selected.has(a.id));
  return (
    <div className="overflow-x-auto scrollbar-thin">
      <table className="w-full min-w-[860px] text-sm">
        <thead className="border-b border-border text-left text-xs text-muted">
          <tr>
            {selection && (
              <th className="w-10 px-3 py-2">
                <input
                  type="checkbox"
                  aria-label="Chọn tất cả cảnh báo trên trang"
                  checked={allSelected}
                  onChange={selection.onToggleAll}
                  className="h-4 w-4 accent-[rgb(var(--primary))]"
                />
              </th>
            )}
            <th className="px-3 py-2 font-medium" aria-sort={sort?.field === 'lastTs' ? (sort.dir === 'asc' ? 'ascending' : 'descending') : undefined}>
              <SortHeader label="Thời gian" field="lastTs" sort={sort} />
            </th>
            <th className="px-3 py-2 font-medium">Host</th>
            <th className="px-3 py-2 font-medium">Mức độ</th>
            <th className="px-3 py-2 text-right font-medium" aria-sort={sort?.field === 'maxScore' ? (sort.dir === 'asc' ? 'ascending' : 'descending') : undefined}>
              <SortHeader label="Điểm" field="maxScore" sort={sort} />
            </th>
            <th className="px-3 py-2 text-right font-medium">Sự kiện</th>
            <th className="px-3 py-2 font-medium">Technique</th>
            <th className="px-3 py-2 font-medium">Trạng thái</th>
            {!compact && <th className="px-3 py-2 font-medium">Nguồn điểm</th>}
          </tr>
        </thead>
        <tbody>
          {alerts.map((a) => (
            <tr
              key={a.id}
              className={cn(
                'cursor-pointer border-b border-border/60 last:border-0 hover:bg-elevated',
                selectedId === a.id && 'bg-primary/10',
              )}
              onClick={() => onOpen(a.id)}
            >
              {selection && (
                <td className="px-3 py-2" onClick={(e) => e.stopPropagation()}>
                  <input
                    type="checkbox"
                    aria-label={`Chọn cảnh báo ${a.hostId} ${a.lastTs}`}
                    checked={selection.selected.has(a.id)}
                    onChange={() => selection.onToggle(a.id)}
                    className="h-4 w-4 accent-[rgb(var(--primary))]"
                  />
                </td>
              )}
              <td className="px-3 py-2">
                <TimeText iso={a.lastTs} />
              </td>
              <td className="px-3 py-2">
                <button
                  type="button"
                  className="font-mono text-xs hover:underline"
                  onClick={(e) => {
                    e.stopPropagation();
                    onOpen(a.id);
                  }}
                  aria-label={`Mở chi tiết cảnh báo trên host ${a.hostId}`}
                >
                  {a.hostId}
                </button>
                {a.injected && (
                  <div className="mt-1">
                    <InjectedBadge />
                  </div>
                )}
              </td>
              <td className="px-3 py-2">
                <SeverityBadge severity={a.severity} />
              </td>
              <td className="px-3 py-2 text-right font-mono text-xs tabular-nums">{formatScore(a.maxScore)}</td>
              <td className="px-3 py-2 text-right tabular-nums">{a.eventCount}</td>
              <td className="px-3 py-2" onClick={(e) => e.stopPropagation()}>
                <div className="flex flex-wrap gap-1">
                  {a.techniques.length === 0 && <span className="text-xs text-muted">UNKNOWN</span>}
                  {a.techniques.slice(0, 3).map((t) => (
                    <TechniqueChip key={t.techniqueId} techniqueId={t.techniqueId} name={t.name} />
                  ))}
                </div>
              </td>
              <td className="px-3 py-2">
                <StatusBadge status={a.status} />
              </td>
              {!compact && (
                <td className="px-3 py-2">
                  <ScoreSourceBadge source={a.scoreSource} />
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
