import { useMemo } from 'react';
import type { CurveSeries } from '@/api/types';
import { axisStyle, EChart, useChartTheme } from '@/components/charts/EChart';
import { entityColor } from '@/components/charts/chartTheme';

interface CurvesChartProps {
  series: CurveSeries[];
  type: 'roc' | 'pr';
  modelOrder: string[];
  aucOf: (modelId: string) => number | null;
}

/** FR-CMP-002: ROC/PR chồng, bật/tắt mô hình qua chú giải, AUC trong chú giải */
export function CurvesChart({ series, type, modelOrder, aucOf }: CurvesChartProps) {
  const t = useChartTheme();
  const option = useMemo(() => {
    const ax = axisStyle(t);
    const name = (id: string) => {
      const auc = aucOf(id);
      return `${id} (AUC ${auc == null ? 'N/A' : auc.toFixed(4)})`;
    };
    return {
      grid: { left: 52, right: 16, top: 16, bottom: 48 },
      legend: { type: 'scroll', orient: 'vertical', right: 0, top: 'middle', textStyle: { color: t.muted, fontSize: 11 } },
      tooltip: {
        trigger: 'item',
        formatter: (p: { seriesName: string; value: [number, number] }) =>
          `${p.seriesName}<br/>${type === 'roc' ? 'FPR' : 'Recall'}: ${p.value[0].toFixed(3)}<br/>${type === 'roc' ? 'TPR' : 'Precision'}: ${p.value[1].toFixed(3)}`,
      },
      xAxis: { type: 'value', min: 0, max: 1, name: type === 'roc' ? 'FPR' : 'Recall', nameLocation: 'middle', nameGap: 28, ...ax },
      yAxis: { type: 'value', min: 0, max: 1, name: type === 'roc' ? 'TPR' : 'Precision', nameLocation: 'middle', nameGap: 36, ...ax },
      series: [
        ...series.map((s) => ({
          name: name(s.modelId),
          type: 'line',
          showSymbol: false,
          lineStyle: { width: s.modelId === 'ensemble' ? 3 : 2 },
          color: entityColor(t, s.modelId, modelOrder),
          data: s.points,
          emphasis: { focus: 'series' },
        })),
        ...(type === 'roc'
          ? [
              {
                name: 'Ngẫu nhiên',
                type: 'line',
                showSymbol: false,
                silent: true,
                lineStyle: { type: 'dashed', width: 1, color: t.axis },
                data: [
                  [0, 0],
                  [1, 1],
                ],
              },
            ]
          : []),
      ],
    };
  }, [series, type, modelOrder, aucOf, t]);
  return (
    <div>
      <EChart option={option} height={360} ariaLabel={`Đường ${type === 'roc' ? 'ROC' : 'Precision-Recall'} chồng của các mô hình`} />
      <p className="text-[11px] text-muted">Bấm tên trong chú giải để ẩn/hiện mô hình. Đường cong từ seed 42, biến thể full.</p>
    </div>
  );
}
