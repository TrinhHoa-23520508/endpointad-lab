import { StompRealtimeClient } from './StompRealtimeClient';
import type { RealtimeClient } from './types';

let factory: () => RealtimeClient = () => new StompRealtimeClient();

/** Lớp mock thay client thật bằng client giả lập */
export function setRealtimeFactory(f: () => RealtimeClient): void {
  factory = f;
}

export function createRealtimeClient(): RealtimeClient {
  return factory();
}
