import { useQueryClient, type QueryKey } from '@tanstack/react-query';
import { useEffect, useRef, useState } from 'react';
import type { AlertsMessage, EventsMessage } from '@/api/types';
import { useTopic } from '@/realtime/RealtimeContext';

const REFRESH_THROTTLE_MS = 2_000;

interface LiveStats {
  eventsReceived: number;
  alertsReceived: number;
  lastAlert: AlertsMessage | null;
}

/**
 * Nhận /topic/events + /topic/alerts của kịch bản đang xem và tải lại (throttle) các truy vấn liên quan,
 * để cảnh báo mới xuất hiện ≤ 2 giây (FR-ING-006).
 */
export function useLiveRefresh(scenario: string, queryKeys: QueryKey[]): LiveStats {
  const queryClient = useQueryClient();
  const [stats, setStats] = useState<LiveStats>({ eventsReceived: 0, alertsReceived: 0, lastAlert: null });
  const pending = useRef(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const keysRef = useRef(queryKeys);
  keysRef.current = queryKeys;

  const scheduleRefresh = () => {
    if (pending.current) return;
    pending.current = true;
    timer.current = setTimeout(() => {
      pending.current = false;
      keysRef.current.forEach((key) => void queryClient.invalidateQueries({ queryKey: key }));
    }, REFRESH_THROTTLE_MS);
  };

  useEffect(
    () => () => {
      if (timer.current) clearTimeout(timer.current);
    },
    [],
  );

  useTopic<EventsMessage>('/topic/events', (msg) => {
    const mine = msg.batch.filter((e) => e.scenario === scenario || scenario === 'ALL');
    if (mine.length === 0) return;
    setStats((s) => ({ ...s, eventsReceived: s.eventsReceived + mine.length }));
    scheduleRefresh();
  });

  useTopic<AlertsMessage>('/topic/alerts', (msg) => {
    if (msg.alert.scenario !== scenario && scenario !== 'ALL') return;
    setStats((s) => ({ ...s, alertsReceived: s.alertsReceived + 1, lastAlert: msg }));
    scheduleRefresh();
  });

  return stats;
}
