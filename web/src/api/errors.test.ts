import { afterEach, describe, expect, it, vi } from 'vitest';
import { apiRequest, configureAuthHandlers, setAccessToken } from './client';
import { ApiError, describeError, errorMessage, parseRetryAfter, toProblem } from './errors';

function json(status: number, body: unknown, headers: Record<string, string> = {}) {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json', ...headers } });
}

describe('ánh xạ lỗi Problem Details → tiếng Việt', () => {
  it('mã đã biết có thông điệp tiếng Việt', () => {
    expect(errorMessage('ALERT_INVALID_STATE')).toMatch(/Không thể chuyển trạng thái/);
    expect(errorMessage('EXPORT_TOO_LARGE')).toMatch(/100\.000/);
    expect(errorMessage('REPLAY_INJECT_UNSUPPORTED')).toMatch(/T2/);
  });

  it('mã lạ dùng message của server', () => {
    expect(errorMessage('SOMETHING_NEW', 'server text')).toBe('server text');
  });

  it('LLM_QUOTA_EXCEEDED kèm số giây Retry-After', () => {
    const err = new ApiError({ code: 'LLM_QUOTA_EXCEEDED', status: 429, message: '' }, 20);
    expect(describeError(err)).toMatch(/20 giây/);
  });

  it('INPUT_INVALID liệt kê trường lỗi', () => {
    const err = new ApiError({ code: 'INPUT_INVALID', status: 400, message: '', details: [{ field: 'q', reason: 'max 200' }] });
    expect(describeError(err)).toContain('q: max 200');
  });

  it('thân lỗi không phải Problem → mã theo HTTP status', () => {
    expect(toProblem(403, null).code).toBe('ACCESS_DENIED');
    expect(toProblem(500, '<html>').code).toBe('INTERNAL_ERROR');
  });

  it('Retry-After dạng giây', () => {
    expect(parseRetryAfter('30')).toBe(30);
    expect(parseRetryAfter(null)).toBeUndefined();
  });
});

describe('apiRequest: 401 → refresh một lần', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    setAccessToken(null);
  });

  it('refresh thành công thì gửi lại với token mới', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(json(401, { code: 'AUTH_TOKEN_EXPIRED', status: 401, message: '' }))
      .mockResolvedValueOnce(json(200, { accessToken: 'new', expiresIn: 3600, user: { id: '1', username: 'a', role: 'ANALYST' } }))
      .mockResolvedValueOnce(json(200, { ok: true }));
    vi.stubGlobal('fetch', fetchMock);
    setAccessToken('old');
    await expect(apiRequest('/overview')).resolves.toEqual({ ok: true });
    expect(fetchMock.mock.calls[1][0]).toBe('/api/v1/auth/refresh');
    expect(fetchMock.mock.calls[2][1].headers.Authorization).toBe('Bearer new');
  });

  it('refresh thất bại thì gọi onSessionExpired và ném AUTH_TOKEN_EXPIRED', async () => {
    const expired = vi.fn();
    configureAuthHandlers({ onSessionExpired: expired, onRefreshed: vi.fn() });
    vi.stubGlobal(
      'fetch',
      vi
        .fn()
        .mockResolvedValueOnce(json(401, { code: 'AUTH_TOKEN_EXPIRED', status: 401, message: '' }))
        .mockResolvedValueOnce(json(401, { code: 'AUTH_TOKEN_EXPIRED', status: 401, message: '' })),
    );
    await expect(apiRequest('/alerts')).rejects.toMatchObject({ code: 'AUTH_TOKEN_EXPIRED' });
    expect(expired).toHaveBeenCalledOnce();
  });

  it('lỗi 429 đọc header Retry-After', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValueOnce(json(429, { code: 'LLM_QUOTA_EXCEEDED', status: 429, message: '' }, { 'Retry-After': '12' })));
    await expect(apiRequest('/alerts/x/explanations/llm', { method: 'POST' })).rejects.toMatchObject({ code: 'LLM_QUOTA_EXCEEDED', retryAfterSeconds: 12 });
  });

  it('mất mạng → NETWORK_ERROR', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValueOnce(new TypeError('Failed to fetch')));
    await expect(apiRequest('/overview')).rejects.toMatchObject({ code: 'NETWORK_ERROR' });
  });
});
