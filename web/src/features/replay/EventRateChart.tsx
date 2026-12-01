import { useMemo } from 'react';
import { axisStyle, EChart, useChartTheme } from '@/components/charts/EChart';
import { formatTimeShort } from '@/lib/format';

export interface RatePoint {
  t: number;
  events: number;
  anomalies: number;
}

/** Biểu đồ tốc độ sự kiện chạy – số điểm giới hạn để giữ ≥ 30 fps (NFR-PERF-003) */
export function EventRateChart({ points }: { points: RatePoint[] }) {
  const t = useChartTheme();
  const option = useMemo(() => {
    const ax = axisStyle(t);
    return {
      animation: false,
      grid: { left: 44, right: 12, top: 28, bottom: 28 },
      legend: { top: 0, left: 0 },
      tooltip: { trigger: 'axis' },
      xAxis: {
        type: 'time',
        ...ax,
        axisLabel: { ...ax.axisLabel, formatter: (v: number) => formatTimeShort(new Date(v).toISOString()) },
        splitLine: { show: false },
      },
      yAxis: { type: 'value', name: 'sự kiện/giây', minInterval: 1, ...ax },
      series: [
        { name: 'Sự kiện/giây', type: 'line', showSymbol: false, lineStyle: { width: 2 }, areaStyle: { opacity: 0.1 }, color: t.series[0], data: points.map((p) => [p.t, p.events]) },
        { name: 'Bất thường/giây', type: 'line', showSymbol: false, lineStyle: { width: 2 }, color: t.series[1], data: points.map((p) => [p.t, p.anomalies]) },
      ],
    };
  }, [points, t]);
  return <EChart option={option} height={220} ariaLabel="Biểu đồ tốc độ sự kiện và bất thường mỗi giây trong phiên phát lại" notMerge={false} />;
}
