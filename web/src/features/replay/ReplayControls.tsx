import { Pause, Play, Square } from 'lucide-react';
import { useEffect, useState } from 'react';
import type { ReplaySession } from '@/api/types';
import { Button } from '@/components/ui/Button';
import { Slider } from '@/components/ui/Slider';
import { TimeText } from '@/components/TimeText';
import { Badge } from '@/components/ui/Badge';
import { REPLAY_SPEEDS } from '@/lib/constants';
import { canReplay, REPLAY_STATE_LABEL } from '@/lib/replayStateMachine';
import { formatInt, formatPercent } from '@/lib/format';

interface ReplayControlsProps {
  session: ReplaySession;
  latencyMs: number | null;
  pending: boolean;
  onCommand: (cmd: 'play' | 'pause' | 'stop') => void;
  onSeek: (percent: number) => void;
  onSpeed: (speed: number) => void;
}

const STATE_TONE = { READY: 'info', PLAYING: 'success', PAUSED: 'warning', STOPPED: 'neutral', FINISHED: 'neutral' } as const;

/** FR-RPL-001: nút bật/tắt theo máy trạng thái ReplaySession (SRS §6.3) */
export function ReplayControls({ session, latencyMs, pending, onCommand, onSeek, onSpeed }: ReplayControlsProps) {
  const [seek, setSeek] = useState(session.progress * 100);
  const [dragging, setDragging] = useState(false);
  useEffect(() => {
    if (!dragging) setSeek(session.progress * 100);
  }, [session.progress, dragging]);
  const s = session.state;
  const can = (c: Parameters<typeof canReplay>[1]) => !pending && canReplay(s, c, session.track);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone={STATE_TONE[s]}>{REPLAY_STATE_LABEL[s]}</Badge>
        <span className="text-xs text-muted">
          Phiên <span className="font-mono">{session.id.slice(0, 8)}</span> · {session.scenario} (track {session.track}) · {session.scoringMode}
        </span>
        {latencyMs != null && <span className="text-xs text-muted">· độ trễ xử lý {latencyMs} ms</span>}
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <Button variant="primary" onClick={() => onCommand('play')} disabled={!can('play')} aria-label="Phát">
          <Play size={16} aria-hidden /> Phát
        </Button>
        <Button onClick={() => onCommand('pause')} disabled={!can('pause')} aria-label="Tạm dừng">
          <Pause size={16} aria-hidden /> Tạm dừng
        </Button>
        <Button variant="danger" onClick={() => onCommand('stop')} disabled={!can('stop')} aria-label="Dừng hẳn">
          <Square size={16} aria-hidden /> Dừng
        </Button>
        <div role="group" aria-label="Tốc độ phát" className="ml-auto flex items-center gap-1">
          <span className="mr-1 text-xs text-muted">Tốc độ</span>
          {REPLAY_SPEEDS.map((v) => (
            <Button
              key={v}
              size="sm"
              variant={session.speed === v ? 'primary' : 'outline'}
              aria-pressed={session.speed === v}
              disabled={!can('speed') || session.speed === v}
              onClick={() => onSpeed(v)}
            >
              {v}×
            </Button>
          ))}
        </div>
      </div>
      <div className="space-y-1.5">
        <div className="flex justify-between text-xs text-muted">
          <span>
            Tiến độ {formatPercent(session.progress)} · {formatInt(session.cursor)} / {formatInt(session.total)} sự kiện
          </span>
          <span>
            Thời gian mô phỏng: <TimeText iso={session.simTime} />
          </span>
        </div>
        <Slider
          value={seek}
          min={0}
          max={100}
          step={1}
          label="Tua tới phần trăm"
          valueText={`${Math.round(seek)}%`}
          disabled={!can('seek')}
          onChange={(v) => {
            setDragging(true);
            setSeek(v);
          }}
          onCommit={(v) => {
            setDragging(false);
            onSeek(v);
          }}
        />
        {!can('seek') && (s === 'READY' || s === 'STOPPED' || s === 'FINISHED') && (
          <p className="text-[11px] text-muted">
            {s === 'READY' ? 'Bấm Phát để bắt đầu; tua/đổi tốc độ khả dụng khi đang phát hoặc tạm dừng.' : 'Phiên đã kết thúc – tạo phiên mới để phát lại.'}
          </p>
        )}
      </div>
    </div>
  );
}
