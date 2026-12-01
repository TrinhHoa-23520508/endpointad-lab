import { useCallback, useMemo } from 'react';
import { useSearchParams } from 'react-router-dom';
import type { Scope } from '@/api/endpoints';
import { DEFAULT_SCENARIO } from '@/lib/constants';

const SCOPE_KEYS = ['scenario', 'from', 'to'] as const;

/** Phạm vi cuối cùng – để liên kết điều hướng giữ kịch bản/khoảng thời gian giữa các trang */
let lastScope: Scope = { scenario: DEFAULT_SCENARIO, from: null, to: null };

export function readScope(params: URLSearchParams): Scope {
  return {
    scenario: params.get('scenario') || lastScope.scenario,
    from: params.get('from') || (params.has('scenario') ? null : lastScope.from),
    to: params.get('to') || (params.has('scenario') ? null : lastScope.to),
  };
}

export function scopeSearch(scope: Scope, extra?: Record<string, string>): string {
  const p = new URLSearchParams();
  p.set('scenario', scope.scenario);
  if (scope.from) p.set('from', scope.from);
  if (scope.to) p.set('to', scope.to);
  Object.entries(extra ?? {}).forEach(([k, v]) => p.set(k, v));
  return `?${p.toString()}`;
}

export function getLastScope(): Scope {
  return lastScope;
}

/** Phạm vi toàn cục (kịch bản + khoảng thời gian) nằm trên URL để chia sẻ được */
export function useScope(): { scope: Scope; setScope: (next: Partial<Scope>) => void } {
  const [params, setParams] = useSearchParams();
  const scenario = params.get('scenario');
  const from = params.get('from');
  const to = params.get('to');
  const scope = useMemo(() => readScope(new URLSearchParams(params)), [scenario, from, to]); // eslint-disable-line react-hooks/exhaustive-deps
  lastScope = scope;

  const setScope = useCallback(
    (next: Partial<Scope>) => {
      setParams((prev) => {
        const p = new URLSearchParams(prev);
        const merged = { ...readScope(prev), ...next };
        SCOPE_KEYS.forEach((k) => {
          const v = merged[k];
          if (v) p.set(k, v);
          else p.delete(k);
        });
        p.delete('page');
        return p;
      });
    },
    [setParams],
  );
  return { scope, setScope };
}
