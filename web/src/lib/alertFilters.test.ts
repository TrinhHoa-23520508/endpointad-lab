import { describe, expect, it } from 'vitest';
import { alertFiltersToQuery, DEFAULT_ALERT_FILTERS, parseAlertFilters, writeAlertFilters } from './alertFilters';

describe('bộ lọc cảnh báo ↔ URL', () => {
  it('đọc đủ các trường từ URL', () => {
    const f = parseAlertFilters(
      new URLSearchParams('scenario=T3&severity=CRITICAL,HIGH&status=NEW&technique=T1003.001&topModel=xgb&scoreSource=ONLINE&q=lsass&page=2&size=50&sort=maxScore,asc&host=h_1'),
    );
    expect(f).toMatchObject({
      scenario: 'T3',
      severity: ['CRITICAL', 'HIGH'],
      status: ['NEW'],
      technique: 'T1003.001',
      topModel: 'xgb',
      scoreSource: 'ONLINE',
      q: 'lsass',
      page: 2,
      size: 50,
      sort: 'maxScore',
      dir: 'asc',
      host: 'h_1',
    });
  });

  it('giá trị không hợp lệ bị bỏ qua, dùng mặc định', () => {
    const f = parseAlertFilters(new URLSearchParams('severity=HUGE,low&size=7&page=-1&scoreSource=x&from=2026-11-21T00:00:00Z&to=2026-11-20T00:00:00Z'));
    expect(f.severity).toEqual(['LOW']);
    expect(f.size).toBe(20);
    expect(f.page).toBe(0);
    expect(f.scoreSource).toBe('');
    expect(f.from).toBeNull();
    expect(f.to).toBeNull();
  });

  it('khứ hồi parse(write(f)) giữ nguyên bộ lọc và giữ tham số khác (alertId)', () => {
    const f = { ...DEFAULT_ALERT_FILTERS, scenario: 'T1', severity: ['CRITICAL' as const], technique: 'T1003.001', page: 3 };
    const p = writeAlertFilters(f, new URLSearchParams('alertId=abc'));
    expect(p.get('alertId')).toBe('abc');
    expect(p.get('severity')).toBe('CRITICAL');
    expect(p.has('size')).toBe(false);
    expect(parseAlertFilters(p)).toEqual(f);
  });

  it('chuyển thành tham số API /alerts', () => {
    const q = alertFiltersToQuery({ ...DEFAULT_ALERT_FILTERS, severity: ['HIGH', 'CRITICAL'] });
    expect(q).toMatchObject({ scenario: 'T1', severity: 'HIGH,CRITICAL', page: 0, size: 20, sort: 'lastTs,desc' });
    expect(alertFiltersToQuery(DEFAULT_ALERT_FILTERS, false)).not.toHaveProperty('page');
  });
});
