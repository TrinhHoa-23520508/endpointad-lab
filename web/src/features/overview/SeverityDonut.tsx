import { useMemo } from 'react';
import type { Severity } from '@/api/types';
import { EChart, useChartTheme } from '@/components/charts/EChart';
import { SEVERITIES, SEVERITY_LABEL } from '@/lib/constants';
import { formatInt } from '@/lib/format';

interface SeverityDonutProps {
  counts: Record<Severity, number>;
  onSelect: (severity: Severity) => void;
}

export function SeverityDonut({ counts, onSelect }: SeverityDonutProps) {
  const t = useChartTheme();
  const total = SEVERITIES.reduce((s, k) => s + (counts[k] ?? 0), 0);
  const option = useMemo(
    () => ({
      tooltip: { trigger: 'item', formatter: '{b}: <b>{c}</b> ({d}%)' },
      legend: { show: false },
      title: undefined,
      series: [
        {
          type: 'pie',
          radius: ['58%', '82%'],
          padAngle: 1,
          itemStyle: { borderColor: t.surface, borderWidth: 2, borderRadius: 3 },
          label: { show: false },
          data: SEVERITIES.map((s) => ({
            name: SEVERITY_LABEL[s],
            value: counts[s] ?? 0,
            severity: s,
            itemStyle: { color: t.severity[s] },
          })),
        },
      ],
      graphic: undefined,
    }),
    [counts, t],
  );
  const onEvents = useMemo(
    () => ({
      click: (p: unknown) => {
        const sev = (p as { data?: { severity?: Severity } }).data?.severity;
        if (sev) onSelect(sev);
      },
    }),
    [onSelect],
  );
  return (
    <div className="flex flex-col items-center gap-3 sm:flex-row">
      <div className="relative w-full max-w-[220px]">
        <EChart option={option} height={200} ariaLabel="Biểu đồ tròn phân bố cảnh báo theo mức độ" onEvents={onEvents} />
        <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
          <span className="text-2xl font-semibold tabular-nums">{formatInt(total)}</span>
          <span className="text-xs text-muted">cảnh báo</span>
        </div>
      </div>
      <ul className="w-full flex-1 space-y-1.5 text-sm">
        {SEVERITIES.map((s) => (
          <li key={s}>
            <button
              type="button"
              onClick={() => onSelect(s)}
              className="flex w-full items-center justify-between rounded px-2 py-1 hover:bg-elevated"
              aria-label={`${SEVERITY_LABEL[s]}: ${counts[s] ?? 0} cảnh báo – xem danh sách`}
            >
              <span className="flex items-center gap-2">
                <span aria-hidden className="h-3 w-3 rounded-sm" style={{ background: t.severity[s] }} />
                {SEVERITY_LABEL[s]}
              </span>
              <span className="tabular-nums text-muted">{formatInt(counts[s] ?? 0)}</span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
