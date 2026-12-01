import { useCallback, useMemo } from 'react';
import { useSearchParams } from 'react-router-dom';
import { parseAlertFilters, writeAlertFilters, type AlertFilters } from '@/lib/alertFilters';

/** Bộ lọc cảnh báo ↔ URL (chia sẻ được); alertId mở drawer chi tiết */
export function useAlertFilters() {
  const [params, setParams] = useSearchParams();
  const key = params.toString();
  const filters = useMemo(() => parseAlertFilters(new URLSearchParams(key)), [key]);
  const alertId = params.get('alertId');

  const update = useCallback(
    (patch: Partial<AlertFilters>, opts: { keepPage?: boolean } = {}) => {
      setParams((prev) => {
        const current = parseAlertFilters(prev);
        const next = { ...current, ...patch };
        if (!opts.keepPage && !('page' in patch)) next.page = 0;
        return writeAlertFilters(next, prev);
      });
    },
    [setParams],
  );

  const replaceParams = useCallback((p: URLSearchParams) => setParams(p, { replace: true }), [setParams]);

  const setAlertId = useCallback(
    (id: string | null) => {
      setParams((prev) => {
        const p = new URLSearchParams(prev);
        if (id) p.set('alertId', id);
        else p.delete('alertId');
        return p;
      });
    },
    [setParams],
  );

  return { filters, alertId, update, setAlertId, rawParams: params, replaceParams };
}
