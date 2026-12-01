import { act, renderHook } from '@testing-library/react';
import type { ReactNode } from 'react';
import { MemoryRouter, useLocation } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import { useAlertFilters } from './useAlertFilters';

function setup(url: string) {
  const wrapper = ({ children }: { children: ReactNode }) => <MemoryRouter initialEntries={[url]}>{children}</MemoryRouter>;
  return renderHook(() => ({ f: useAlertFilters(), loc: useLocation() }), { wrapper });
}

describe('useAlertFilters', () => {
  it('đổi bộ lọc ghi lên URL và về trang 0', () => {
    const { result } = setup('/alerts?scenario=T1&page=4');
    act(() => result.current.f.update({ severity: ['CRITICAL'], technique: 'T1003.001' }));
    const params = new URLSearchParams(result.current.loc.search);
    expect(params.get('severity')).toBe('CRITICAL');
    expect(params.get('technique')).toBe('T1003.001');
    expect(params.has('page')).toBe(false);
    expect(result.current.f.filters.severity).toEqual(['CRITICAL']);
  });

  it('alertId trên URL mở/đóng drawer mà không mất bộ lọc', () => {
    const { result } = setup('/alerts?scenario=T3&status=NEW');
    act(() => result.current.f.setAlertId('a-1'));
    expect(result.current.f.alertId).toBe('a-1');
    expect(result.current.f.filters.status).toEqual(['NEW']);
    act(() => result.current.f.setAlertId(null));
    expect(new URLSearchParams(result.current.loc.search).has('alertId')).toBe(false);
    expect(result.current.f.filters.scenario).toBe('T3');
  });
});
