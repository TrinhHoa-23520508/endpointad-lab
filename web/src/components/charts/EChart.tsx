import ReactEChartsCore from 'echarts-for-react/lib/core';
import * as echarts from 'echarts/core';
import { BarChart, HeatmapChart, LineChart, PieChart, ScatterChart } from 'echarts/charts';
import {
  AriaComponent,
  BrushComponent,
  DataZoomComponent,
  GridComponent,
  LegendComponent,
  MarkAreaComponent,
  MarkLineComponent,
  MarkPointComponent,
  ToolboxComponent,
  TooltipComponent,
  VisualMapComponent,
} from 'echarts/components';
import { CanvasRenderer } from 'echarts/renderers';
import { useMemo } from 'react';
import { useTheme } from '@/theme/ThemeContext';
import { chartTheme, type ChartTheme } from './chartTheme';

echarts.use([
  BarChart,
  HeatmapChart,
  LineChart,
  PieChart,
  ScatterChart,
  AriaComponent,
  BrushComponent,
  DataZoomComponent,
  GridComponent,
  LegendComponent,
  MarkAreaComponent,
  MarkLineComponent,
  MarkPointComponent,
  ToolboxComponent,
  TooltipComponent,
  VisualMapComponent,
  CanvasRenderer,
]);

export type EChartsOption = echarts.EChartsCoreOption;
export type EChartsInstance = echarts.ECharts;

interface EChartProps {
  option: EChartsOption;
  height?: number | string;
  ariaLabel: string;
  onEvents?: Record<string, (params: unknown, chart: EChartsInstance) => void>;
  onChartReady?: (chart: EChartsInstance) => void;
  notMerge?: boolean;
}

function baseOption(t: ChartTheme): EChartsOption {
  return {
    backgroundColor: 'transparent',
    color: t.series,
    aria: { enabled: true },
    textStyle: { color: t.text, fontFamily: 'Inter, Segoe UI, system-ui, sans-serif' },
    tooltip: {
      backgroundColor: t.tooltipBg,
      borderColor: t.axis,
      textStyle: { color: t.text, fontSize: 12 },
    },
    legend: { textStyle: { color: t.muted }, inactiveColor: t.axis },
  };
}

/** Bọc ECharts theo chủ đề sáng/tối; trục/lưới dùng màu chìm */
export function EChart({ option, height = 280, ariaLabel, onEvents, onChartReady, notMerge = true }: EChartProps) {
  const { resolved } = useTheme();
  const merged = useMemo(() => ({ ...baseOption(chartTheme(resolved)), ...option }), [option, resolved]);
  return (
    <div role="img" aria-label={ariaLabel} style={{ height }}>
      <ReactEChartsCore
        echarts={echarts}
        option={merged}
        notMerge={notMerge}
        lazyUpdate
        style={{ height: '100%', width: '100%' }}
        onEvents={onEvents}
        onChartReady={onChartReady}
      />
    </div>
  );
}

export function axisStyle(t: ChartTheme) {
  return {
    axisLine: { lineStyle: { color: t.axis } },
    axisTick: { show: false },
    axisLabel: { color: t.muted, fontSize: 11 },
    splitLine: { lineStyle: { color: t.grid } },
    nameTextStyle: { color: t.muted },
  };
}

export function useChartTheme(): ChartTheme {
  const { resolved } = useTheme();
  return useMemo(() => chartTheme(resolved), [resolved]);
}
