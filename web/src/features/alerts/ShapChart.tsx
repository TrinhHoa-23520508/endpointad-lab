import { useMemo } from 'react';
import type { ShapItem } from '@/api/types';
import { axisStyle, EChart, useChartTheme } from '@/components/charts/EChart';
import { formatScore } from '@/lib/format';

/** FR-XAI-001: top-5 SHAP – nhãn tiếng Việt, đóng góp có dấu (đỏ đẩy lên bất thường, xanh kéo xuống) */
export function ShapChart({ items }: { items: ShapItem[] }) {
  const t = useChartTheme();
  const sorted = useMemo(() => [...items].sort((a, b) => Math.abs(a.contribution) - Math.abs(b.contribution)), [items]);
  const option = useMemo(() => {
    const ax = axisStyle(t);
    return {
      grid: { left: 8, right: 48, top: 8, bottom: 24, containLabel: true },
      tooltip: {
        trigger: 'item',
        formatter: (p: { dataIndex: number }) => {
          const it = sorted[p.dataIndex];
          return `<b>${it.labelVi}</b><br/>Đặc trưng: ${it.feature}<br/>Giá trị: ${formatScore(it.value, 3)}<br/>Đóng góp: ${it.contribution >= 0 ? '+' : ''}${formatScore(it.contribution, 4)}`;
        },
      },
      xAxis: { type: 'value', ...ax, name: 'Đóng góp SHAP', nameLocation: 'middle', nameGap: 22 },
      yAxis: {
        type: 'category',
        ...ax,
        data: sorted.map((i) => i.labelVi),
        axisLabel: { ...ax.axisLabel, width: 180, overflow: 'truncate' },
        splitLine: { show: false },
      },
      series: [
        {
          type: 'bar',
          barMaxWidth: 18,
          data: sorted.map((i) => ({
            value: i.contribution,
            itemStyle: { color: i.contribution >= 0 ? t.severity.CRITICAL : t.series[0], borderRadius: 3 },
          })),
          label: {
            show: true,
            position: 'right',
            color: t.text,
            fontSize: 11,
            formatter: (p: { value: number }) => `${p.value >= 0 ? '+' : ''}${p.value.toFixed(3)}`,
          },
        },
      ],
    };
  }, [sorted, t]);
  return (
    <div>
      <EChart option={option} height={200} ariaLabel="Biểu đồ thanh 5 đặc trưng đóng góp SHAP lớn nhất" />
      <table className="sr-only">
        <caption>Top-5 SHAP</caption>
        <tbody>
          {items.map((i) => (
            <tr key={i.feature}>
              <td>{i.labelVi}</td>
              <td>{i.value}</td>
              <td>{i.contribution}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="text-[11px] text-muted">Đỏ: đẩy điểm về phía bất thường · Xanh: kéo về bình thường.</p>
    </div>
  );
}
