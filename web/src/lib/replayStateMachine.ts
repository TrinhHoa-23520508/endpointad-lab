import type { ReplayState, Track } from '@/api/types';

export type ReplayCommand = 'play' | 'pause' | 'stop' | 'seek' | 'speed' | 'inject';

/** SRS §3.16 – máy trạng thái ReplaySession */
const ALLOWED: Record<ReplayState, ReplayCommand[]> = {
  READY: ['play', 'stop'],
  PLAYING: ['pause', 'stop', 'seek', 'speed', 'inject'],
  PAUSED: ['play', 'stop', 'seek', 'speed', 'inject'],
  STOPPED: [],
  FINISHED: [],
};

/** Inject chỉ áp dụng cho track W (FR-RPL-002) */
export function canReplay(state: ReplayState | null | undefined, command: ReplayCommand, track?: Track): boolean {
  if (!state) return false;
  if (command === 'inject' && track !== 'W') return false;
  return ALLOWED[state].includes(command);
}

export function isReplayActive(state: ReplayState | null | undefined): boolean {
  return state === 'READY' || state === 'PLAYING' || state === 'PAUSED';
}

export const REPLAY_STATE_LABEL: Record<ReplayState, string> = {
  READY: 'Sẵn sàng',
  PLAYING: 'Đang phát',
  PAUSED: 'Tạm dừng',
  STOPPED: 'Đã dừng',
  FINISHED: 'Hoàn tất',
};
