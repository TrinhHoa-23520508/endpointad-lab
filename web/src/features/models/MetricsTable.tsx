import type { MetricsResponse, MetricValue } from '@/api/types';
import { NaValue } from '@/components/NaValue';
import { cn } from '@/lib/cn';
import { LOWER_IS_BETTER, METRIC_LABEL } from '@/lib/constants';
import { formatScore } from '@/lib/format';

function bestModel(data: MetricsResponse, metric: string): string | null {
  let best: { id: string; v: number } | null = null;
  const lower = LOWER_IS_BETTER.has(metric);
  for (const r of data.rows) {
    const m = r.metrics[metric];
    if (!m || m.status !== 'OK' || m.mean == null) continue;
    if (!best || (lower ? m.mean < best.v : m.mean > best.v)) best = { id: r.modelId, v: m.mean };
  }
  return best?.id ?? null;
}

function digitsFor(metric: string): number {
  return metric === 'train_seconds' || metric === 'infer_ms_per_1000' ? 2 : 4;
}

function Cell({ m, metric }: { m: MetricValue | undefined; metric: string }) {
  if (!m || m.status === 'N/A' || m.mean == null) return <NaValue reason={m?.reason} />;
  const d = digitsFor(metric);
  return (
    <span className="tabular-nums">
      {formatScore(m.mean, d)}
      {m.std != null && <span className="text-muted"> ± {formatScore(m.std, d)}</span>}
    </span>
  );
}

/** FR-CMP-001: mean ± std (n_seeds), tô đậm tốt nhất mỗi cột, N/A có lý do; số liệu đúng metrics.json (4 chữ số) */
export function MetricsTable({ data }: { data: MetricsResponse }) {
  const best = Object.fromEntries(data.metricNames.map((m) => [m, bestModel(data, m)]));
  return (
    <div className="overflow-x-auto scrollbar-thin">
      <table className="w-full min-w-[1000px] text-xs">
        <thead className="border-b border-border text-left text-muted">
          <tr>
            <th className="px-3 py-2 font-medium">Mô hình</th>
            <th className="px-3 py-2 text-right font-medium">n_seeds</th>
            {data.metricNames.map((m) => (
              <th key={m} className="px-3 py-2 text-right font-medium">
                {METRIC_LABEL[m] ?? m}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {data.rows.map((r) => (
            <tr key={r.modelId} className={cn('border-b border-border/60', r.modelId === 'ensemble' && 'bg-primary/5')}>
              <td className="px-3 py-2 font-mono font-medium">
                {r.modelId}
                {r.status !== 'OK' && (
                  <span className="ml-2">
                    <NaValue reason={r.reason} />
                  </span>
                )}
              </td>
              <td className="px-3 py-2 text-right tabular-nums">{r.nSeeds}</td>
              {data.metricNames.map((m) => (
                <td
                  key={m}
                  className={cn('px-3 py-2 text-right', best[m] === r.modelId && 'font-bold text-fg underline decoration-primary decoration-2 underline-offset-4')}
                  aria-label={best[m] === r.modelId ? `Tốt nhất cột ${METRIC_LABEL[m] ?? m}` : undefined}
                >
                  <Cell m={r.metrics[m]} metric={m} />
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
