export const BACKOFF_BASE_MS = 1_000;
export const BACKOFF_MAX_MS = 30_000;

/** FR-ING-006: kết nối lại sau 1–2–4–8… giây, tối đa 30 giây. attempt bắt đầu từ 0. */
export function reconnectDelayMs(attempt: number): number {
  const exp = Math.min(Math.max(attempt, 0), 10);
  return Math.min(BACKOFF_BASE_MS * 2 ** exp, BACKOFF_MAX_MS);
}
