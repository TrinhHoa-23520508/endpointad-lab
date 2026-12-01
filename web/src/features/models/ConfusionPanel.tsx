import { useQuery } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { modelsApi } from '@/api/endpoints';
import type { ConfusionGrid } from '@/api/types';
import { DataState } from '@/components/DataState';
import { NaValue } from '@/components/NaValue';
import { Button } from '@/components/ui/Button';
import { Select } from '@/components/ui/Field';
import { Slider } from '@/components/ui/Slider';
import { formatInt, formatScore } from '@/lib/format';

const STEP = 0.01;

export function roundToGrid(v: number): number {
  return Math.round(v / STEP) * STEP;
}

function rowAt(grid: ConfusionGrid, threshold: number) {
  return grid.rows.reduce((best, r) => (Math.abs(r.threshold - threshold) < Math.abs(best.threshold - threshold) ? r : best), grid.rows[0]);
}

function Metric({ label, value }: { label: string; value: number | null }) {
  return (
    <div className="rounded border border-border bg-elevated px-3 py-2">
      <div className="text-[11px] text-muted">{label}</div>
      <div className="font-mono text-sm font-semibold">{value == null ? <NaValue reason="ZERO_DENOMINATOR" /> : formatScore(value)}</div>
    </div>
  );
}

function Matrix({ tp, fp, tn, fn }: { tp: number; fp: number; tn: number; fn: number }) {
  const cell = 'flex flex-col items-center justify-center rounded p-3 text-center';
  return (
    <div className="grid grid-cols-[auto_1fr_1fr] gap-1 text-xs" role="table" aria-label="Ma trận nhầm lẫn">
      <div />
      <div className="text-center text-muted" role="columnheader">Dự đoán: Bất thường</div>
      <div className="text-center text-muted" role="columnheader">Dự đoán: Bình thường</div>
      <div className="flex items-center pr-2 text-muted" role="rowheader">Thật: Tấn công</div>
      <div className={`${cell} bg-success/15`} role="cell">
        <span className="text-lg font-semibold tabular-nums">{formatInt(tp)}</span>TP
      </div>
      <div className={`${cell} bg-danger/15`} role="cell">
        <span className="text-lg font-semibold tabular-nums">{formatInt(fn)}</span>FN
      </div>
      <div className="flex items-center pr-2 text-muted" role="rowheader">Thật: Bình thường</div>
      <div className={`${cell} bg-warning/15`} role="cell">
        <span className="text-lg font-semibold tabular-nums">{formatInt(fp)}</span>FP
      </div>
      <div className={`${cell} bg-elevated`} role="cell">
        <span className="text-lg font-semibold tabular-nums">{formatInt(tn)}</span>TN
      </div>
    </div>
  );
}

/** FR-CMP-002/003: ma trận nhầm lẫn + thanh trượt ngưỡng 0,00–1,00 bước 0,01 từ confusion_grid (không gọi mô hình) */
export function ConfusionPanel({ scenario, models }: { scenario: string; models: string[] }) {
  const [model, setModel] = useState(models.includes('ensemble') ? 'ensemble' : (models[0] ?? ''));
  const [threshold, setThreshold] = useState<number | null>(null);
  useEffect(() => {
    if (!models.includes(model)) setModel(models.includes('ensemble') ? 'ensemble' : (models[0] ?? ''));
  }, [models, model]);
  const q = useQuery({
    queryKey: ['confusion', scenario, model],
    queryFn: () => modelsApi.confusionGrid(scenario, model),
    enabled: !!model,
  });
  useEffect(() => {
    if (q.data) setThreshold(roundToGrid(q.data.tau ?? 0.5));
  }, [q.data]);

  const grid = q.data;
  const th = threshold ?? 0.5;
  const row = grid && grid.rows.length ? rowAt(grid, th) : null;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <label htmlFor="cm-model" className="text-xs text-muted">
          Mô hình
        </label>
        <Select id="cm-model" value={model} onChange={(e) => setModel(e.target.value)}>
          {models.map((m) => (
            <option key={m} value={m}>
              {m}
            </option>
          ))}
        </Select>
        {grid?.tau != null && (
          <Button size="sm" variant="ghost" onClick={() => setThreshold(roundToGrid(grid.tau ?? 0.5))}>
            Về τ = {grid.tau.toFixed(2)}
          </Button>
        )}
      </div>
      <DataState isLoading={q.isLoading} error={q.error} onRetry={() => void q.refetch()} isEmpty={!!grid && grid.rows.length === 0} emptyTitle="Không có confusion grid cho mô hình này">
        {grid && row && (
          <div className="grid gap-6 lg:grid-cols-2">
            <div className="space-y-3">
              <div className="flex items-baseline justify-between text-sm">
                <span>Ngưỡng</span>
                <span className="font-mono text-lg font-semibold">{th.toFixed(2)}</span>
              </div>
              <div className="relative pt-4">
                {grid.tau != null && (
                  <span
                    className="absolute top-0 -translate-x-1/2 text-[10px] font-semibold text-danger"
                    style={{ left: `${grid.tau * 100}%` }}
                    aria-hidden
                  >
                    τ▼
                  </span>
                )}
                <Slider
                  value={th}
                  min={0}
                  max={1}
                  step={STEP}
                  onChange={(v) => setThreshold(roundToGrid(v))}
                  label="Ngưỡng phân loại"
                  valueText={`Ngưỡng ${th.toFixed(2)}`}
                />
              </div>
              <Matrix tp={row.tp} fp={row.fp} tn={row.tn} fn={row.fn} />
            </div>
            <div className="grid grid-cols-2 content-start gap-2">
              <Metric label="Precision" value={row.precision} />
              <Metric label="Recall" value={row.recall} />
              <Metric label="F1" value={row.f1} />
              <Metric label="FPR" value={row.fpr} />
              <p className="col-span-2 text-[11px] text-muted">
                Giá trị đọc từ <code>confusion_grid.csv</code> (seed 42, full) trên điểm chuẩn hóa; tại τ (làm tròn lưới) khớp ma trận nhầm lẫn của artifact.
              </p>
            </div>
          </div>
        )}
      </DataState>
    </div>
  );
}
