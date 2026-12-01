import type { Severity } from '@/api/types';
import type { ResolvedTheme } from '@/theme/ThemeContext';

export interface ChartTheme {
  text: string;
  muted: string;
  grid: string;
  axis: string;
  surface: string;
  tooltipBg: string;
  series: string[];
  severity: Record<Severity, string>;
  good: string;
  warn: string;
  bad: string;
  primary: string;
  anomaly: string;
  sequential: string[];
}

/** Bảng màu phân loại cố định thứ tự (đã kiểm CVD theo dataviz reference palette) */
const SERIES_LIGHT = ['#257de0', '#f47230', '#00b894', '#f2a600', '#ee7fac', '#008a17', '#6a4ce2', '#ec4647'];
const SERIES_DARK = ['#338ced', '#e76624', '#00a888', '#d28e05', '#e24d8b', '#0aac23', '#9887ef', '#eb6263'];

const SEVERITY_COLORS: Record<Severity, string> = {
  CRITICAL: '#ef4444',
  HIGH: '#f97316',
  MEDIUM: '#eab308',
  LOW: '#3b82f6',
};

export function chartTheme(mode: ResolvedTheme): ChartTheme {
  const dark = mode === 'dark';
  return {
    text: dark ? '#e2e8f0' : '#111827',
    muted: dark ? '#94a3b8' : '#4b5563',
    grid: dark ? '#1f2a3d' : '#e5e7eb',
    axis: dark ? '#334155' : '#cbd5e1',
    surface: dark ? '#111723' : '#ffffff',
    tooltipBg: dark ? '#182030' : '#ffffff',
    series: dark ? SERIES_DARK : SERIES_LIGHT,
    severity: SEVERITY_COLORS,
    good: dark ? '#22c55e' : '#15803d',
    warn: dark ? '#eab308' : '#ca8a04',
    bad: dark ? '#ef4444' : '#dc2626',
    primary: dark ? '#38bdf8' : '#1d4ed8',
    anomaly: '#ef4444',
    sequential: dark
      ? ['#0e3d7e', '#1757ac', '#2370cd', '#338ced', '#6aabf1', '#9dc8f7']
      : ['#cce3fd', '#9dc8f7', '#6aabf1', '#338ced', '#2370cd', '#1757ac', '#0e3d7e'],
  };
}

/** Màu theo thực thể (mô hình), không theo thứ hạng: chỉ số trong danh sách mô hình ổn định từ API */
export function entityColor(theme: ChartTheme, id: string, orderedIds: string[]): string {
  const idx = orderedIds.indexOf(id);
  return theme.series[(idx >= 0 ? idx : orderedIds.length) % theme.series.length];
}
