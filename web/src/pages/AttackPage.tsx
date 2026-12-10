import { useQuery } from '@tanstack/react-query';
import { Flag } from 'lucide-react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { attackApi } from '@/api/endpoints';
import type { Heatmap, HeatmapCell } from '@/api/types';
import { useChartTheme } from '@/components/charts/EChart';
import type { ChartTheme } from '@/components/charts/chartTheme';
import { DataState } from '@/components/DataState';
import { PageHeader } from '@/components/PageHeader';
import { Card, CardBody, CardHeader } from '@/components/ui/Card';
import { Segmented } from '@/components/ui/Tabs';
import { Tooltip } from '@/components/ui/Tooltip';
import { scopeSearch, useScope } from '@/hooks/useScope';
import { formatInt, formatPercent } from '@/lib/format';

/** Thứ tự tactic theo ATT&CK Enterprise Matrix */
const ENTERPRISE_ORDER = [
  'Reconnaissance',
  'Resource Development',
  'Initial Access',
  'Execution',
  'Persistence',
  'Privilege Escalation',
  'Defense Evasion',
  'Credential Access',
  'Discovery',
  'Lateral Movement',
  'Collection',
  'Command and Control',
  'Exfiltration',
  'Impact',
];

function orderTactics(tactics: string[]): string[] {
  const rank = (t: string) => {
    const i = ENTERPRISE_ORDER.indexOf(t);
    return i < 0 ? ENTERPRISE_ORDER.length : i;
  };
  return [...tactics].sort((a, b) => rank(a) - rank(b));
}

/** Thang log cho chế độ đếm (FR-ATK-001) */
function countColor(t: ChartTheme, count: number, max: number): string {
  if (count <= 0) return 'transparent';
  const steps = t.sequential;
  const ratio = Math.log10(count + 1) / Math.log10(max + 1);
  return steps[Math.min(steps.length - 1, Math.floor(ratio * (steps.length - 1) + 0.5))];
}

/** FR-ATK-002: xanh (Recall ≥ 0,5), vàng (0 < R < 0,5), đỏ (0) */
function coverageClass(recall: number | null | undefined): { cls: string; label: string } {
  if (recall == null) return { cls: 'bg-elevated', label: 'N/A' };
  if (recall >= 0.5) return { cls: 'bg-success/25 border-success/60', label: 'Phát hiện tốt' };
  if (recall > 0) return { cls: 'bg-warning/25 border-warning/60', label: 'Phát hiện một phần' };
  return { cls: 'bg-danger/25 border-danger/60', label: 'Bỏ sót' };
}

function CellButton({ cell, mode, max, onOpen }: { cell: HeatmapCell; mode: Heatmap['mode']; max: number; onOpen: () => void }) {
  const t = useChartTheme();
  const cov = coverageClass(cell.recall);
  const bg = countColor(t, cell.count, max);
  const idx = t.sequential.indexOf(bg);
  const startsLight = t.sequential[0] === '#cce3fd';
  const textColor = startsLight ? (idx >= 3 ? '#ffffff' : '#0b1220') : idx >= 4 ? '#0b1220' : '#ffffff';
  const tip = (
    <div className="space-y-0.5">
      <div className="font-semibold">
        {cell.techniqueId} – {cell.name}
      </div>
      <div>Tactic: {cell.tactic}</div>
      {mode === 'count' ? (
        <div>Số cảnh báo (tin cậy ≥ MEDIUM): {formatInt(cell.count)}</div>
      ) : (
        <div>
          Phát hiện {cell.detected ?? 0}/{(cell.detected ?? 0) + (cell.missed ?? 0)} · Recall {cell.recall == null ? 'N/A' : formatPercent(cell.recall)}
        </div>
      )}
      {cell.leakageFlag && <div>⚑ Cờ rò rỉ (leakage_flag)</div>}
    </div>
  );
  return (
    <Tooltip content={tip}>
      <button
        type="button"
        onClick={onOpen}
        className={`w-full rounded border px-2 py-1.5 text-left text-xs transition hover:ring-2 hover:ring-primary ${mode === 'coverage' ? cov.cls : 'border-border'}`}
        style={mode === 'count' ? { background: bg, color: textColor } : undefined}
        aria-label={`${cell.techniqueId} ${cell.name}: ${mode === 'count' ? `${cell.count} cảnh báo` : cov.label}. Mở danh sách cảnh báo`}
      >
        <div className="flex items-center justify-between gap-1">
          <span className="font-mono font-semibold">{cell.techniqueId}</span>
          {cell.leakageFlag && <Flag size={11} aria-label="Cờ rò rỉ" />}
        </div>
        <div className="truncate opacity-90">{cell.name}</div>
        <div className="mt-0.5 font-semibold tabular-nums">
          {mode === 'count' ? formatInt(cell.count) : `${cell.detected ?? 0}/${(cell.detected ?? 0) + (cell.missed ?? 0)}`}
        </div>
      </button>
    </Tooltip>
  );
}

function Legend({ mode, max }: { mode: Heatmap['mode']; max: number }) {
  const t = useChartTheme();
  if (mode === 'coverage') {
    return (
      <div className="flex flex-wrap gap-3 text-xs text-muted">
        <span className="flex items-center gap-1"><span className="h-3 w-5 rounded border border-success/60 bg-success/25" />Recall ≥ 0,5</span>
        <span className="flex items-center gap-1"><span className="h-3 w-5 rounded border border-warning/60 bg-warning/25" />0 &lt; Recall &lt; 0,5</span>
        <span className="flex items-center gap-1"><span className="h-3 w-5 rounded border border-danger/60 bg-danger/25" />Recall = 0 (bỏ sót)</span>
        <span className="flex items-center gap-1"><Flag size={12} />Cờ rò rỉ</span>
      </div>
    );
  }
  const ticks = [1, Math.round(Math.sqrt(max)), max].filter((v, i, a) => v > 0 && a.indexOf(v) === i);
  return (
    <div className="flex items-center gap-2 text-xs text-muted">
      Số cảnh báo (thang log):
      <span className="flex h-3 w-40 overflow-hidden rounded">
        {t.sequential.map((c) => (
          <span key={c} className="flex-1" style={{ background: c }} />
        ))}
      </span>
      {ticks.map((v) => (
        <span key={v} className="tabular-nums">
          {formatInt(v)}
        </span>
      ))}
    </div>
  );
}

export default function AttackPage() {
  const { scope } = useScope();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const mode: Heatmap['mode'] = searchParams.get('mode') === 'coverage' ? 'coverage' : 'count';
  const setMode = (next: Heatmap['mode']) =>
    setSearchParams(
      (prev) => {
        const params = new URLSearchParams(prev);
        params.set('mode', next);
        return params;
      },
      { replace: true },
    );
  const q = useQuery({ queryKey: ['heatmap', mode, scope], queryFn: () => attackApi.heatmap(mode, scope) });
  const data = q.data;
  const tactics = data ? orderTactics(data.tactics.length ? data.tactics : [...new Set(data.cells.map((c) => c.tactic))]) : [];
  const max = Math.max(1, ...(data?.cells.map((c) => c.count) ?? [1]));
  const visibleTactics = tactics.filter((t) => data?.cells.some((c) => c.tactic === t));

  return (
    <div className="space-y-4">
      <PageHeader
        title="Bản đồ ATT&CK"
        description="Tactic × technique theo ATT&CK Enterprise; bấm ô để mở danh sách cảnh báo đã lọc"
        actions={
          <Segmented
            label="Chế độ"
            value={mode}
            onChange={setMode}
            options={[
              { value: 'count', label: 'Số cảnh báo' },
              { value: 'coverage', label: 'Phát hiện / Bỏ sót (T3)' },
            ]}
          />
        }
      />
      <Card>
        <CardHeader title={mode === 'count' ? 'Technique có ≥ 1 cảnh báo (tin cậy ≥ MEDIUM)' : 'Độ bao phủ technique cấy (T3)'} actions={<Legend mode={mode} max={max} />} />
        <CardBody>
          <DataState
            isLoading={q.isLoading}
            error={q.error}
            onRetry={() => void q.refetch()}
            isEmpty={!!data && data.cells.length === 0}
            emptyTitle={data?.note ?? 'Chưa có technique nào trong phạm vi này'}
            emptyHint={
              mode === 'coverage'
                ? 'Chế độ Phát hiện/Bỏ sót chỉ có ý nghĩa với kịch bản T3 (technique cấy). Hãy chọn T3 ở thanh trên.'
                : 'Chỉ technique có tin cậy ≥ MEDIUM được đếm. Thử đổi kịch bản hoặc khoảng thời gian.'
            }
          >
            <div className="overflow-x-auto scrollbar-thin pb-2">
              <div className="grid gap-2" style={{ gridTemplateColumns: `repeat(${visibleTactics.length}, minmax(150px, 1fr))` }}>
                {visibleTactics.map((tactic) => (
                  <div key={tactic} className="flex flex-col gap-1.5">
                    <h3 className="min-h-[2.5rem] border-b-2 border-primary/50 pb-1 text-xs font-semibold">{tactic}</h3>
                    {data?.cells
                      .filter((c) => c.tactic === tactic)
                      .sort((a, b) => b.count - a.count)
                      .map((cell) => (
                        <CellButton
                          key={`${tactic}-${cell.techniqueId}`}
                          cell={cell}
                          mode={mode}
                          max={max}
                          onOpen={() => navigate({ pathname: '/alerts', search: scopeSearch(scope, { technique: cell.techniqueId }) })}
                        />
                      ))}
                  </div>
                ))}
              </div>
            </div>
          </DataState>
        </CardBody>
      </Card>
    </div>
  );
}
