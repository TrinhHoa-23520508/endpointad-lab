import { describe, expect, it } from 'vitest';
import { reconnectDelayMs } from './backoff';

describe('backoff kết nối lại (FR-ING-006)', () => {
  it('1–2–4–8–16 rồi giới hạn 30 giây', () => {
    expect([0, 1, 2, 3, 4, 5, 6, 20].map(reconnectDelayMs)).toEqual([1000, 2000, 4000, 8000, 16000, 30000, 30000, 30000]);
  });
});
