import { useMemo } from 'react';
import type { TimelinePoint } from '@/api/types';
import { axisStyle, EChart, useChartTheme, type EChartsInstance } from '@/components/charts/EChart';
import { formatAxisTime, formatInt, formatTs } from '@/lib/format';

interface TimelineChartProps {
  points: TimelinePoint[];
  bucket: string;
  onRangeSelect: (fromIso: string, toIso: string) => void;
}

interface BrushEndParams {
  areas?: { coordRange?: [number, number] }[];
}

/** FR-OVR-002: sự kiện + bất thường theo bucket, brush chọn khoảng → cập nhật bộ lọc thời gian */
export function TimelineChart({ points, bucket, onRangeSelect }: TimelineChartProps) {
  const t = useChartTheme();
  const option = useMemo(() => {
    const ax = axisStyle(t);
    const criticalPoints = points
      .filter((p) => (p.critical ?? 0) > 0)
      .map((p) => ({ coord: [Date.parse(p.ts), p.anomalies], value: p.critical, name: 'Critical' }));
    return {
      grid: { left: 56, right: 56, top: 40, bottom: 64 },
      legend: { top: 4, left: 0, data: ['Sự kiện', 'Bất thường', 'Cảnh báo'] },
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'line' },
        formatter: (params: { axisValue: number; marker: string; seriesName: string; value: [number, number] }[]) => {
          if (!params.length) return '';
          const head = `${formatTs(new Date(params[0].axisValue).toISOString(), false)} (UTC+7)`;
          const rows = params.map((p) => `${p.marker} ${p.seriesName}: <b>${formatInt(p.value[1])}</b>`);
          return [head, ...rows].join('<br/>');
        },
      },
      toolbox: {
        right: 8,
        top: 0,
        feature: { brush: { type: ['lineX', 'clear'], title: { lineX: 'Chọn khoảng thời gian', clear: 'Bỏ chọn' } } },
        iconStyle: { borderColor: t.muted },
      },
      brush: { xAxisIndex: 0, brushLink: 'all', brushStyle: { color: 'rgba(56,189,248,0.15)', borderColor: t.primary } },
      dataZoom: [
        { type: 'inside', xAxisIndex: 0, moveOnMouseMove: false },
        { type: 'slider', xAxisIndex: 0, height: 18, bottom: 12, borderColor: t.axis, textStyle: { color: t.muted } },
      ],
      xAxis: { type: 'time', ...ax, axisLabel: { ...ax.axisLabel, formatter: (v: number) => formatAxisTime(v) }, splitLine: { show: false } },
      yAxis: [{ type: 'value', name: 'Số lượng', ...ax }],
      series: [
        {
          name: 'Sự kiện',
          type: 'line',
          showSymbol: false,
          lineStyle: { width: 2 },
          areaStyle: { opacity: 0.08 },
          color: t.series[0],
          data: points.map((p) => [Date.parse(p.ts), p.events]),
        },
        {
          name: 'Bất thường',
          type: 'line',
          showSymbol: false,
          lineStyle: { width: 2 },
          color: t.series[1],
          data: points.map((p) => [Date.parse(p.ts), p.anomalies]),
          markPoint: criticalPoints.length
            ? {
                symbol: 'triangle',
                symbolSize: 10,
                itemStyle: { color: t.severity.CRITICAL },
                label: { show: false },
                data: criticalPoints,
                tooltip: { formatter: 'Có cảnh báo Critical' },
              }
            : undefined,
        },
        {
          name: 'Cảnh báo',
          type: 'bar',
          barMaxWidth: 6,
          color: t.series[7],
          itemStyle: { borderRadius: [2, 2, 0, 0] },
          data: points.map((p) => [Date.parse(p.ts), p.alerts]),
        },
      ],
    };
  }, [points, t]);

  const enableBrush = (chart: EChartsInstance) => {
    chart.dispatchAction({ type: 'takeGlobalCursor', key: 'brush', brushOption: { brushType: 'lineX', brushMode: 'single' } });
  };

  const onEvents = useMemo(
    () => ({
      brushEnd: (params: unknown, chart: EChartsInstance) => {
        const range = (params as BrushEndParams).areas?.[0]?.coordRange;
        if (!range) return;
        const [start, end] = range;
        chart.dispatchAction({ type: 'brush', areas: [] });
        if (end > start) onRangeSelect(new Date(start).toISOString(), new Date(end).toISOString());
      },
    }),
    [onRangeSelect],
  );

  return (
    <div>
      <EChart
        option={option}
        height={300}
        ariaLabel={`Biểu đồ thời gian số sự kiện, bất thường và cảnh báo theo bucket ${bucket}`}
        onEvents={onEvents}
        onChartReady={enableBrush}
        notMerge={false}
      />
      <p className="mt-1 text-xs text-muted">
        Bucket: {bucket}. Kéo chuột ngang trên biểu đồ để lọc KPI và top-N theo khoảng đã chọn; cuộn chuột để phóng to.
        Tam giác đỏ: thời điểm có cảnh báo Critical.
      </p>
    </div>
  );
}
