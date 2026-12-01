import { useQuery } from '@tanstack/react-query';
import { useCallback, useMemo, useState } from 'react';
import { modelsApi } from '@/api/endpoints';
import type { MetricsResponse } from '@/api/types';
import { DataState } from '@/components/DataState';
import { NaValue } from '@/components/NaValue';
import { PageHeader } from '@/components/PageHeader';
import { TechniqueChip } from '@/components/TechniqueChip';
import { TimeText } from '@/components/TimeText';
import { Badge } from '@/components/ui/Badge';
import { Card, CardBody, CardHeader } from '@/components/ui/Card';
import { Segmented } from '@/components/ui/Tabs';
import { ConfusionPanel } from '@/features/models/ConfusionPanel';
import { CurvesChart } from '@/features/models/CurvesChart';
import { MetricsTable } from '@/features/models/MetricsTable';
import { useScope } from '@/hooks/useScope';
import { formatPercent, formatScore } from '@/lib/format';

type Variant = 'full' | 'dedup';
const EVAL_SCENARIOS = ['T1', 'T2', 'T3'] as const;
type EvalScenario = (typeof EVAL_SCENARIOS)[number];
const SCENARIO_TRACK: Record<EvalScenario, 'W' | 'L'> = { T1: 'W', T2: 'L', T3: 'W' };

function metricMean(m: MetricsResponse | undefined, modelId: string, metric: string): number | null {
  const v = m?.rows.find((r) => r.modelId === modelId)?.metrics[metric];
  return v && v.status === 'OK' ? v.mean : null;
}

export default function ModelsPage() {
  const { scope } = useScope();
  const initial = (EVAL_SCENARIOS as readonly string[]).includes(scope.scenario) ? (scope.scenario as EvalScenario) : 'T1';
  const [scenario, setScenario] = useState<EvalScenario>(initial);
  const [variant, setVariant] = useState<Variant>('full');
  const [curveType, setCurveType] = useState<'roc' | 'pr'>('roc');

  const registry = useQuery({ queryKey: ['models'], queryFn: modelsApi.models, staleTime: 300_000 });
  const metrics = useQuery({ queryKey: ['metrics', scenario, variant], queryFn: () => modelsApi.metrics(scenario, variant) });
  const trackModels = useMemo(
    () => (registry.data?.models ?? []).filter((m) => m.track === SCENARIO_TRACK[scenario] && m.status === 'OK').map((m) => m.modelId),
    [registry.data, scenario],
  );
  const curveModels = useMemo(() => [...trackModels, ...(trackModels.includes('ensemble') ? [] : ['ensemble'])], [trackModels]);
  const modelOrder = useMemo(() => [...new Set((registry.data?.models ?? []).map((m) => m.modelId))], [registry.data]);
  const curves = useQuery({
    queryKey: ['curves', scenario, curveType, curveModels],
    queryFn: () => modelsApi.curves(scenario, curveModels, curveType),
    enabled: curveModels.length > 0,
  });
  const ablation = useQuery({ queryKey: ['ablation'], queryFn: modelsApi.ablation, staleTime: 300_000 });
  const ablationRows = (ablation.data?.rows ?? []).filter((r) => r.scenario === scenario);

  const aucOf = useCallback(
    (id: string) => {
      const fromSeries = curves.data?.series.find((s) => s.modelId === id)?.auc;
      return fromSeries ?? metricMean(metrics.data, id, curveType === 'roc' ? 'auc_roc' : 'auc_pr');
    },
    [curves.data, metrics.data, curveType],
  );

  return (
    <div className="space-y-4">
      <PageHeader
        title="So sánh mô hình"
        description={
          registry.data ? (
            <>
              Run <span className="font-mono">{registry.data.runId ?? '—'}</span> · hợp đồng {registry.data.contractVersion ?? '—'} · nạp lúc{' '}
              <TimeText iso={registry.data.importedAt} />
            </>
          ) : undefined
        }
        actions={
          <>
            <Segmented
              label="Kịch bản đánh giá"
              value={scenario}
              onChange={setScenario}
              options={EVAL_SCENARIOS.map((s) => ({ value: s, label: s }))}
            />
            <Segmented
              label="Biến thể dữ liệu"
              value={variant}
              onChange={setVariant}
              options={[
                { value: 'full', label: 'Đầy đủ (full)' },
                { value: 'dedup', label: 'Khử trùng (dedup)' },
              ]}
            />
          </>
        }
      />

      <Card>
        <CardHeader
          title={`Bảng metric – ${scenario} / ${variant}`}
          description={
            metrics.data
              ? `Chính sách ngưỡng ${metrics.data.policy} · mean ± std trên các seed · tô đậm + gạch chân = tốt nhất mỗi cột`
              : undefined
          }
        />
        <DataState
          isLoading={metrics.isLoading}
          error={metrics.error}
          onRetry={() => void metrics.refetch()}
          isEmpty={!!metrics.data && metrics.data.rows.length === 0}
          emptyTitle="Chưa có metric cho kịch bản này"
          emptyHint="ADMIN cần nạp artifact có metrics.json."
        >
          {metrics.data && <MetricsTable data={metrics.data} />}
        </DataState>
      </Card>

      <div className="grid gap-4 xl:grid-cols-2">
        <Card>
          <CardHeader
            title="Đường cong ROC / PR"
            actions={
              <Segmented
                label="Loại đường cong"
                value={curveType}
                onChange={setCurveType}
                options={[
                  { value: 'roc', label: 'ROC' },
                  { value: 'pr', label: 'PR' },
                ]}
              />
            }
          />
          <CardBody>
            <DataState
              isLoading={curves.isLoading || registry.isLoading}
              error={curves.error ?? registry.error}
              onRetry={() => void curves.refetch()}
              isEmpty={!!curves.data && curves.data.series.length === 0}
              emptyTitle="Không có đường cong"
            >
              {curves.data && <CurvesChart series={curves.data.series} type={curveType} modelOrder={modelOrder} aucOf={aucOf} />}
            </DataState>
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="Ma trận nhầm lẫn & thanh trượt ngưỡng" description="0,00–1,00 bước 0,01; vạch τ = ngưỡng đã chọn trên validation" />
          <CardBody>
            {curveModels.length > 0 ? <ConfusionPanel scenario={scenario} models={curveModels} /> : <NaValue reason="NO_DATA" />}
          </CardBody>
        </Card>
      </div>

      {scenario === 'T3' && metrics.data?.perTechnique && metrics.data.perTechnique.length > 0 && (
        <Card>
          <CardHeader title="Recall theo technique (T3)" description="Ensemble tại τ của T1 (BR-04)" />
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="border-b border-border text-left text-xs text-muted">
                <tr>
                  <th className="px-3 py-2">Technique</th>
                  <th className="px-3 py-2 text-right">Phát hiện / tổng</th>
                  <th className="px-3 py-2 text-right">Recall</th>
                  <th className="px-3 py-2">Cờ rò rỉ</th>
                </tr>
              </thead>
              <tbody>
                {metrics.data.perTechnique.map((p) => (
                  <tr key={p.techniqueId} className="border-b border-border/60">
                    <td className="px-3 py-2">
                      <TechniqueChip techniqueId={p.techniqueId} name={p.name} /> <span className="text-xs">{p.name}</span>
                    </td>
                    <td className="px-3 py-2 text-right tabular-nums">
                      {p.detected} / {p.total}
                    </td>
                    <td className="px-3 py-2 text-right tabular-nums">{p.recall == null ? <NaValue reason="NO_POSITIVE" /> : formatPercent(p.recall)}</td>
                    <td className="px-3 py-2">{p.leakageFlag ? <Badge tone="warning">Nghi rò rỉ</Badge> : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      <div className="grid gap-4 xl:grid-cols-2">
        <Card>
          <CardHeader title="Danh sách mô hình (model_registry.json)" />
          <DataState isLoading={registry.isLoading} error={registry.error} onRetry={() => void registry.refetch()} isEmpty={registry.data?.models.length === 0}>
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead className="border-b border-border text-left text-muted">
                  <tr>
                    <th className="px-3 py-2">Mô hình</th>
                    <th className="px-3 py-2">Track</th>
                    <th className="px-3 py-2">Họ</th>
                    <th className="px-3 py-2">Giám sát</th>
                    <th className="px-3 py-2 text-right">τ</th>
                    <th className="px-3 py-2">Chính sách</th>
                    <th className="px-3 py-2">Trạng thái</th>
                  </tr>
                </thead>
                <tbody>
                  {registry.data?.models.map((m) => (
                    <tr key={`${m.modelId}-${m.track}`} className="border-b border-border/60">
                      <td className="px-3 py-2 font-mono">{m.modelId}</td>
                      <td className="px-3 py-2">{m.track}</td>
                      <td className="px-3 py-2">{m.family}</td>
                      <td className="px-3 py-2">{m.supervised ? 'Có' : 'Không'}</td>
                      <td className="px-3 py-2 text-right font-mono">{m.tau == null ? <NaValue reason={m.reason} /> : formatScore(m.tau)}</td>
                      <td className="px-3 py-2">{m.policy ?? '—'}</td>
                      <td className="px-3 py-2">{m.status === 'OK' ? <Badge tone="success">OK</Badge> : <NaValue reason={m.reason} />}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </DataState>
        </Card>
        <Card>
          <CardHeader title={`Ablation – ${scenario}`} description="Từ ablation.json: mô hình đơn, ensemble đều/tối ưu, bỏ-một (loo)" />
          <DataState isLoading={ablation.isLoading} error={ablation.error} isEmpty={!!ablation.data && ablationRows.length === 0} emptyTitle="Không có dòng ablation cho kịch bản này">
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead className="border-b border-border text-left text-muted">
                  <tr>
                    <th className="px-3 py-2">Cấu hình</th>
                    <th className="px-3 py-2 text-right">AUC-PR</th>
                    <th className="px-3 py-2 text-right">F1</th>
                    <th className="px-3 py-2 text-right">Recall</th>
                  </tr>
                </thead>
                <tbody>
                  {ablationRows.map((r) => (
                    <tr key={r.config} className="border-b border-border/60">
                      <td className="px-3 py-2 font-mono">{r.config}</td>
                      {(['auc_pr', 'f1', 'recall'] as const).map((k) => (
                        <td key={k} className="px-3 py-2 text-right font-mono">
                          {r[k] == null ? <NaValue /> : formatScore(r[k])}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </DataState>
        </Card>
      </div>

      <Card>
        <CardHeader title="Ghi chú giao thức đánh giá" />
        <CardBody className="space-y-1.5 text-sm text-muted">
          <p>• Cùng benchmark, split, biến đổi đặc trưng, chính sách ngưỡng và công cụ metric cho mọi mô hình; báo cáo từng kịch bản trước khi tổng hợp.</p>
          <p>• Ngưỡng τ và trọng số ensemble chỉ chọn trên validation (BR-04); T3 dùng lại τ của T1. P1/P2 là chính sách chọn ngưỡng ghi trong artifact.</p>
          <p>• Mọi khẳng định “tốt hơn” cần mean ± std trên 3 seed {'{13, 42, 2026}'}; chênh lệch nhỏ hơn tổng độ lệch chuẩn được coi là tương đương.</p>
          <p>• Không so sánh trực tiếp metric giữa các kịch bản khác dữ liệu; không suy rộng sang môi trường doanh nghiệp.</p>
          <p>• Kết quả “quá đẹp” (F1 ≥ 0,99 hoặc AUC-ROC ≥ 0,999) phải điều tra rò rỉ – xem trang Benchmark.</p>
          <p>• N/A nghĩa là không tính được (kèm lý do), không phải 0 (BR-14). Số liệu hiển thị lấy nguyên từ metrics.json, làm tròn 4 chữ số.</p>
        </CardBody>
      </Card>
    </div>
  );
}
