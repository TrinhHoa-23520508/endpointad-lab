import { screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import type { ReplaySession, ReplayState, Track } from '@/api/types';
import { canReplay } from '@/lib/replayStateMachine';
import { renderWithProviders } from '@/test/render';
import { ReplayControls } from './ReplayControls';

function session(state: ReplayState, track: Track = 'W'): ReplaySession {
  return {
    id: 'sess-123456',
    owner: 'analyst',
    scenario: track === 'W' ? 'T1' : 'T2',
    track,
    speed: 10,
    scoringMode: 'ONLINE',
    state,
    cursor: 50,
    total: 100,
    progress: 0.5,
    simTime: '2026-11-20T00:00:00Z',
    createdAt: '2026-11-20T00:00:00Z',
    injections: [],
  };
}

function renderControls(state: ReplayState) {
  renderWithProviders(<ReplayControls session={session(state)} latencyMs={10} pending={false} onCommand={vi.fn()} onSeek={vi.fn()} onSpeed={vi.fn()} />);
  return {
    play: screen.getByRole('button', { name: 'Phát' }),
    pause: screen.getByRole('button', { name: 'Tạm dừng' }),
    stop: screen.getByRole('button', { name: 'Dừng hẳn' }),
    speed50: screen.getByRole('button', { name: '50×' }),
    seek: screen.getByRole('slider', { name: 'Tua tới phần trăm' }),
  };
}

describe('ReplayControls bật/tắt theo trạng thái (SRS §6.3)', () => {
  it('READY: chỉ Phát và Dừng', () => {
    const c = renderControls('READY');
    expect(c.play).toBeEnabled();
    expect(c.stop).toBeEnabled();
    expect(c.pause).toBeDisabled();
    expect(c.speed50).toBeDisabled();
    expect(c.seek).toHaveAttribute('data-disabled');
  });

  it('PLAYING: Tạm dừng, Dừng, tua, đổi tốc độ; không Phát', () => {
    const c = renderControls('PLAYING');
    expect(c.play).toBeDisabled();
    expect(c.pause).toBeEnabled();
    expect(c.stop).toBeEnabled();
    expect(c.speed50).toBeEnabled();
    expect(c.seek).not.toHaveAttribute('data-disabled');
  });

  it('PAUSED: Phát lại được, không Tạm dừng', () => {
    const c = renderControls('PAUSED');
    expect(c.play).toBeEnabled();
    expect(c.pause).toBeDisabled();
  });

  it.each(['STOPPED', 'FINISHED'] as ReplayState[])('%s: mọi lệnh bị khóa', (state) => {
    const c = renderControls(state);
    [c.play, c.pause, c.stop, c.speed50].forEach((b) => expect(b).toBeDisabled());
  });
});

describe('canReplay inject', () => {
  it('chỉ track W khi PLAYING/PAUSED', () => {
    expect(canReplay('PLAYING', 'inject', 'W')).toBe(true);
    expect(canReplay('PAUSED', 'inject', 'W')).toBe(true);
    expect(canReplay('READY', 'inject', 'W')).toBe(false);
    expect(canReplay('PLAYING', 'inject', 'L')).toBe(false);
  });
});
