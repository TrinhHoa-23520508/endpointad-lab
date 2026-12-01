import * as DM from '@radix-ui/react-dropdown-menu';
import { Brain, Cpu, LogOut, Menu, Monitor, Moon, Sun, UserCircle } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '@/auth/AuthContext';
import { Button } from '@/components/ui/Button';
import { Select } from '@/components/ui/Field';
import { Tooltip } from '@/components/ui/Tooltip';
import { useScope } from '@/hooks/useScope';
import { useSystemStatus, useUploadScenarios } from '@/hooks/useSystemStatus';
import { BASE_SCENARIOS, SCENARIO_LABEL } from '@/lib/constants';
import { cn } from '@/lib/cn';
import { useRealtimeStatus } from '@/realtime/RealtimeContext';
import type { ConnectionStatus } from '@/realtime/types';
import { useTheme, type ThemePreference } from '@/theme/ThemeContext';
import { TimeRangeSelect } from './TimeRangeSelect';

const ROLE_LABEL = { ADMIN: 'Quản trị viên', ANALYST: 'Phân tích viên', VIEWER: 'Người xem' };

const WS_LABEL: Record<ConnectionStatus, { text: string; dot: string }> = {
  connected: { text: 'Thời gian thực: đã kết nối', dot: 'bg-success' },
  connecting: { text: 'Thời gian thực: đang kết nối…', dot: 'bg-warning animate-pulse' },
  reconnecting: { text: 'Thời gian thực: mất kết nối, đang thử lại…', dot: 'bg-danger animate-pulse' },
  idle: { text: 'Thời gian thực: chưa kết nối', dot: 'bg-muted' },
};

function ConnectionIndicator() {
  const status = useRealtimeStatus();
  const s = WS_LABEL[status];
  return (
    <Tooltip content={s.text}>
      <span tabIndex={0} className="flex items-center gap-1.5 text-xs text-muted" aria-label={s.text}>
        <span aria-hidden className={cn('h-2.5 w-2.5 rounded-full', s.dot)} />
        <span className="hidden xl:inline">WS</span>
      </span>
    </Tooltip>
  );
}

function ServiceIndicators() {
  const { data, isError } = useSystemStatus();
  const mlUp = !isError && data?.ml.status === 'UP';
  const mlText = isError
    ? 'Không lấy được trạng thái hệ thống'
    : mlUp
      ? `ML Service: hoạt động${data?.ml.latencyMs != null ? ` (${data.ml.latencyMs} ms)` : ''}`
      : 'ML Service: không phản hồi – dùng điểm tính sẵn (PRECOMPUTED)';
  const llmOn = !!data?.llm.configured;
  const llmText = llmOn ? `LLM: đã cấu hình (${data?.llm.provider ?? '—'})` : 'LLM: chưa cấu hình – chỉ dùng diễn giải tính sẵn';
  return (
    <div className="flex items-center gap-2">
      <Tooltip content={mlText}>
        <span tabIndex={0} aria-label={mlText} className={cn('flex items-center gap-1 text-xs', mlUp ? 'text-success' : 'text-danger')}>
          <Cpu size={14} aria-hidden />
          <span className="hidden lg:inline">ML {mlUp ? 'UP' : 'DOWN'}</span>
        </span>
      </Tooltip>
      <Tooltip content={llmText}>
        <span tabIndex={0} aria-label={llmText} className={cn('flex items-center gap-1 text-xs', llmOn ? 'text-success' : 'text-muted')}>
          <Brain size={14} aria-hidden />
          <span className="hidden lg:inline">LLM {llmOn ? 'ON' : 'OFF'}</span>
        </span>
      </Tooltip>
    </div>
  );
}

const THEME_OPTIONS: { value: ThemePreference; label: string; icon: typeof Sun }[] = [
  { value: 'dark', label: 'Tối', icon: Moon },
  { value: 'light', label: 'Sáng', icon: Sun },
  { value: 'system', label: 'Theo hệ điều hành', icon: Monitor },
];

function UserMenu() {
  const { user, logout } = useAuth();
  const { preference, setPreference } = useTheme();
  const navigate = useNavigate();
  if (!user) return null;
  const item = 'flex cursor-pointer items-center gap-2 rounded px-2 py-1.5 text-sm outline-none data-[highlighted]:bg-elevated';
  return (
    <DM.Root>
      <DM.Trigger asChild>
        <Button variant="ghost" size="sm" aria-label="Tài khoản">
          <UserCircle size={18} aria-hidden />
          <span className="hidden sm:inline">{user.username}</span>
        </Button>
      </DM.Trigger>
      <DM.Portal>
        <DM.Content align="end" sideOffset={6} className="z-50 min-w-[220px] rounded-md border border-border bg-surface p-1 shadow-xl">
          <div className="px-2 py-1.5 text-xs text-muted">
            <div className="font-medium text-fg">{user.username}</div>
            {ROLE_LABEL[user.role]} ({user.role})
          </div>
          <DM.Separator className="my-1 h-px bg-border" />
          <DM.Label className="px-2 py-1 text-xs text-muted">Giao diện</DM.Label>
          <DM.RadioGroup value={preference} onValueChange={(v) => setPreference(v as ThemePreference)}>
            {THEME_OPTIONS.map((o) => (
              <DM.RadioItem key={o.value} value={o.value} className={item}>
                <o.icon size={14} aria-hidden />
                {o.label}
                <DM.ItemIndicator className="ml-auto text-primary">●</DM.ItemIndicator>
              </DM.RadioItem>
            ))}
          </DM.RadioGroup>
          <DM.Separator className="my-1 h-px bg-border" />
          <DM.Item
            className={item}
            onSelect={() => {
              void logout().then(() => navigate('/login', { replace: true }));
            }}
          >
            <LogOut size={14} aria-hidden /> Đăng xuất
          </DM.Item>
        </DM.Content>
      </DM.Portal>
    </DM.Root>
  );
}

function ThemeToggle() {
  const { resolved, setPreference } = useTheme();
  const next = resolved === 'dark' ? 'light' : 'dark';
  return (
    <Button
      variant="ghost"
      size="icon"
      onClick={() => setPreference(next)}
      aria-label={resolved === 'dark' ? 'Chuyển giao diện sáng' : 'Chuyển giao diện tối'}
    >
      {resolved === 'dark' ? <Sun size={16} /> : <Moon size={16} />}
    </Button>
  );
}

export function TopBar({ onMenu }: { onMenu: () => void }) {
  const { scope, setScope } = useScope();
  const uploads = useUploadScenarios();
  const uploadScenarios = (uploads.data ?? []).map((j) => ({ value: j.scenario, label: `${j.scenario} (${j.fileName})` }));
  const known = [...BASE_SCENARIOS, ...uploadScenarios.map((u) => u.value)] as string[];

  return (
    <header className="sticky top-0 z-30 flex h-14 items-center gap-2 border-b border-border bg-surface/95 px-3 backdrop-blur sm:gap-3 sm:px-4">
      <Button variant="ghost" size="icon" className="lg:hidden" onClick={onMenu} aria-label="Mở menu điều hướng">
        <Menu size={18} />
      </Button>
      <label htmlFor="scenario-select" className="sr-only">
        Kịch bản
      </label>
      <Select
        id="scenario-select"
        value={scope.scenario}
        onChange={(e) => setScope({ scenario: e.target.value })}
        className="h-8 max-w-[200px] text-xs"
      >
        {BASE_SCENARIOS.map((s) => (
          <option key={s} value={s}>
            {SCENARIO_LABEL[s]}
          </option>
        ))}
        {uploadScenarios.map((u) => (
          <option key={u.value} value={u.value}>
            {u.label}
          </option>
        ))}
        {!known.includes(scope.scenario) && <option value={scope.scenario}>{scope.scenario}</option>}
      </Select>
      <TimeRangeSelect from={scope.from} to={scope.to} onChange={(from, to) => setScope({ from, to })} />
      <div className="ml-auto flex items-center gap-2 sm:gap-3">
        <ConnectionIndicator />
        <ServiceIndicators />
        <ThemeToggle />
        <UserMenu />
      </div>
    </header>
  );
}
