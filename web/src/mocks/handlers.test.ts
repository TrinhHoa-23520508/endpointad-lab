import { describe, expect, it } from 'vitest';
import { handle, type MockResponse } from './handlers';

function call(method: string, url: string, body?: unknown, token = 'mock-token-u-admin'): MockResponse {
  const u = new URL(url, 'http://x');
  return handle({ method, path: u.pathname, query: u.searchParams, body, headers: new Headers({ Authorization: `Bearer ${token}` }) });
}

describe('lớp mock trả đúng hình dạng hợp đồng', () => {
  it.each([
    '/system/status',
    '/overview?scenario=T1',
    '/timeline?scenario=T3',
    '/alerts?scenario=T1&severity=CRITICAL&page=0&size=20',
    '/hosts?scenario=T2&sort=riskScore,desc',
    '/models',
    '/metrics?scenario=T3&variant=dedup',
    '/curves?scenario=T1&models=xgb,ensemble&type=pr',
    '/confusion-grid?scenario=T1&model=ensemble',
    '/ablation',
    '/attack/heatmap?mode=coverage&scenario=T3',
    '/replay/attack-library',
    '/uploads',
    '/benchmark/stats',
    '/benchmark/datasheet',
    '/benchmark/leakage',
    '/settings',
    '/admin/users',
    '/admin/imports/available',
    '/admin/audit?page=0&size=20',
  ])('GET %s → 200', (url) => {
    expect(call('GET', url).status).toBe(200);
  });

  it('chi tiết cảnh báo + ngữ cảnh + chuyển trạng thái theo máy trạng thái', () => {
    const page = call('GET', '/alerts?scenario=T1&status=NEW').body as { content: { id: string }[] };
    const id = page.content[0].id;
    const detail = call('GET', `/alerts/${id}`).body as { events: { event_uid: string }[]; shapTop5: unknown[] };
    expect(detail.events.length).toBeGreaterThan(0);
    expect(call('GET', `/events/${detail.events[0].event_uid}/context`).status).toBe(200);
    expect(call('PATCH', `/alerts/${id}/status`, { status: 'FALSE_POSITIVE' }).status).toBe(400);
    expect(call('PATCH', `/alerts/${id}/status`, { status: 'RESOLVED' }).status).toBe(200);
    expect((call('PATCH', `/alerts/${id}/status`, { status: 'ACKNOWLEDGED' }).body as { code: string }).code).toBe('ALERT_INVALID_STATE');
  });

  it('phân quyền: VIEWER bị 403 khi xuất CSV, thiếu token → 401', () => {
    expect(call('GET', '/alerts/export.csv?scenario=T1', undefined, 'mock-token-u-viewer').status).toBe(403);
    expect(call('GET', '/overview', undefined, 'none').status).toBe(401);
  });

  it('phiên phát lại: lệnh sai trạng thái → 409, T2 không chèn được', () => {
    const s = call('POST', '/replay/sessions', { scenario: 'T2', speed: 10, scoringMode: 'ONLINE' }, 'mock-token-u-analyst').body as { id: string };
    expect(call('POST', `/replay/sessions/${s.id}/pause`, undefined, 'mock-token-u-analyst').status).toBe(409);
    expect(call('POST', `/replay/sessions/${s.id}/play`, undefined, 'mock-token-u-analyst').status).toBe(200);
    expect(call('POST', `/replay/sessions/${s.id}/inject`, { attackScenarioId: 'evtx_t1003_001_a', targetHostId: 'h' }, 'mock-token-u-analyst').status).toBe(422);
  });
});
