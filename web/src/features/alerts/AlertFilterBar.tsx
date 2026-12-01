import { useQuery } from '@tanstack/react-query';
import { RotateCcw, Search } from 'lucide-react';
import { useEffect, useState } from 'react';
import { modelsApi } from '@/api/endpoints';
import type { AlertStatus, ScoreSource, Severity } from '@/api/types';
import { Button } from '@/components/ui/Button';
import { Input, Select } from '@/components/ui/Field';
import type { AlertFilters } from '@/lib/alertFilters';
import { countActiveFilters } from '@/lib/alertFilters';
import { cn } from '@/lib/cn';
import {
  ALERT_STATUSES,
  SCORE_SOURCE_LABEL,
  SCORE_SOURCES,
  SEARCH_MAX_LENGTH,
  SEVERITIES,
  SEVERITY_LABEL,
  STATUS_LABEL,
} from '@/lib/constants';
import { SEVERITY_STYLE } from '@/components/SeverityBadge';

interface AlertFilterBarProps {
  filters: AlertFilters;
  onChange: (patch: Partial<AlertFilters>) => void;
}

const TEXT_DEBOUNCE_MS = 400;

function toggle<T>(list: T[], value: T): T[] {
  return list.includes(value) ? list.filter((v) => v !== value) : [...list, value];
}

/** Ô văn bản cập nhật URL sau khi ngừng gõ */
function DebouncedInput({
  id,
  value,
  onCommit,
  placeholder,
  maxLength,
  className,
}: {
  id: string;
  value: string;
  onCommit: (v: string) => void;
  placeholder: string;
  maxLength?: number;
  className?: string;
}) {
  const [draft, setDraft] = useState(value);
  useEffect(() => setDraft(value), [value]);
  useEffect(() => {
    if (draft === value) return;
    const t = setTimeout(() => onCommit(draft.trim()), TEXT_DEBOUNCE_MS);
    return () => clearTimeout(t);
  }, [draft, value, onCommit]);
  return (
    <Input
      id={id}
      value={draft}
      maxLength={maxLength}
      placeholder={placeholder}
      onChange={(e) => setDraft(e.target.value)}
      onKeyDown={(e) => {
        if (e.key === 'Enter') onCommit(draft.trim());
      }}
      className={className}
    />
  );
}

export function AlertFilterBar({ filters, onChange }: AlertFilterBarProps) {
  const models = useQuery({ queryKey: ['models'], queryFn: modelsApi.models, staleTime: 300_000 });
  const modelIds = (models.data?.models ?? []).map((m) => m.modelId);
  const active = countActiveFilters(filters);

  return (
    <div className="space-y-3 border-b border-border p-4">
      <div className="flex flex-wrap items-center gap-2">
        <div className="relative min-w-[240px] flex-1">
          <label htmlFor="flt-q" className="sr-only">
            Tìm trong process_name / command_line
          </label>
          <Search size={14} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-muted" aria-hidden />
          <DebouncedInput
            id="flt-q"
            value={filters.q}
            onCommit={(q) => onChange({ q })}
            placeholder="Tìm toàn văn process_name, command_line…"
            maxLength={SEARCH_MAX_LENGTH}
            className="pl-8"
          />
        </div>
        <label htmlFor="flt-host" className="sr-only">
          Host
        </label>
        <DebouncedInput id="flt-host" value={filters.host} onCommit={(host) => onChange({ host })} placeholder="Host (h_…)" className="w-40" />
        <label htmlFor="flt-tech" className="sr-only">
          Technique
        </label>
        <DebouncedInput
          id="flt-tech"
          value={filters.technique}
          onCommit={(technique) => onChange({ technique: technique.toUpperCase() })}
          placeholder="Technique (T1003.001)"
          className="w-44"
        />
        <label htmlFor="flt-model" className="sr-only">
          Mô hình đóng góp lớn nhất
        </label>
        <Select id="flt-model" value={filters.topModel} onChange={(e) => onChange({ topModel: e.target.value })} className="w-44">
          <option value="">Mọi mô hình (top)</option>
          {modelIds.map((m) => (
            <option key={m} value={m}>
              {m}
            </option>
          ))}
        </Select>
        <label htmlFor="flt-source" className="sr-only">
          Nguồn điểm
        </label>
        <Select
          id="flt-source"
          value={filters.scoreSource}
          onChange={(e) => onChange({ scoreSource: e.target.value as ScoreSource | '' })}
          className="w-40"
        >
          <option value="">Mọi nguồn điểm</option>
          {SCORE_SOURCES.map((s) => (
            <option key={s} value={s}>
              {SCORE_SOURCE_LABEL[s]}
            </option>
          ))}
        </Select>
      </div>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <fieldset className="flex flex-wrap items-center gap-1.5">
          <legend className="sr-only">Mức độ</legend>
          <span className="mr-1 text-xs text-muted">Mức độ:</span>
          {SEVERITIES.map((s: Severity) => {
            const on = filters.severity.includes(s);
            return (
              <button
                key={s}
                type="button"
                aria-pressed={on}
                onClick={() => onChange({ severity: toggle(filters.severity, s) })}
                className={cn(
                  'inline-flex items-center gap-1.5 rounded border px-2 py-1 text-xs',
                  on ? SEVERITY_STYLE[s].badge : 'border-border text-muted hover:text-fg',
                )}
              >
                <span aria-hidden className={cn('h-2 w-2 rounded-full', SEVERITY_STYLE[s].dot)} />
                {SEVERITY_LABEL[s]}
              </button>
            );
          })}
        </fieldset>
        <fieldset className="flex flex-wrap items-center gap-1.5">
          <legend className="sr-only">Trạng thái</legend>
          <span className="mr-1 text-xs text-muted">Trạng thái:</span>
          {ALERT_STATUSES.map((s: AlertStatus) => {
            const on = filters.status.includes(s);
            return (
              <button
                key={s}
                type="button"
                aria-pressed={on}
                onClick={() => onChange({ status: toggle(filters.status, s) })}
                className={cn(
                  'rounded border px-2 py-1 text-xs',
                  on ? 'border-primary/60 bg-primary/15 text-fg' : 'border-border text-muted hover:text-fg',
                )}
              >
                {STATUS_LABEL[s]}
              </button>
            );
          })}
        </fieldset>
        {active > 0 && (
          <Button
            size="sm"
            variant="ghost"
            className="ml-auto"
            onClick={() => onChange({ host: '', severity: [], status: [], technique: '', topModel: '', scoreSource: '', q: '' })}
          >
            <RotateCcw size={14} aria-hidden /> Xóa {active} bộ lọc
          </Button>
        )}
      </div>
    </div>
  );
}
