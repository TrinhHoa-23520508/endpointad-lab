import { API_BASE } from '@/lib/constants';
import { setRealtimeFactory } from '@/realtime/factory';
import { handle } from './handlers';
import { MockRealtimeClient } from './realtime';

const LATENCY_MS = [120, 320];

function delay(): Promise<void> {
  const ms = LATENCY_MS[0] + Math.random() * (LATENCY_MS[1] - LATENCY_MS[0]);
  return new Promise((r) => setTimeout(r, ms));
}

async function readBody(init: RequestInit | undefined): Promise<unknown> {
  const body = init?.body;
  if (body instanceof FormData) return body;
  if (typeof body === 'string') {
    try {
      return JSON.parse(body);
    } catch {
      return body;
    }
  }
  return undefined;
}

/** Lớp mock chỉ bật khi VITE_USE_MOCKS=true; được import động nên không vào bản build production */
export function installMocks(): void {
  const realFetch = window.fetch.bind(window);
  window.fetch = async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(typeof input === 'string' ? input : input instanceof URL ? input.href : input.url, window.location.origin);
    if (!url.pathname.startsWith(API_BASE)) return realFetch(input, init);
    await delay();
    const res = handle({
      method: (init?.method ?? 'GET').toUpperCase(),
      path: url.pathname.slice(API_BASE.length),
      query: url.searchParams,
      body: await readBody(init),
      headers: new Headers(init?.headers),
    });
    const headers = new Headers(res.headers);
    if (res.raw !== undefined) return new Response(res.raw, { status: res.status, headers });
    if (res.status === 204 || res.body === undefined) return new Response(null, { status: res.status, headers });
    if (!headers.has('Content-Type')) headers.set('Content-Type', 'application/json');
    return new Response(JSON.stringify(res.body), { status: res.status, headers });
  };
  setRealtimeFactory(() => new MockRealtimeClient());
  console.info('[EndpointAD] Chế độ mock đang bật – dữ liệu giả, không gọi backend.');
}
