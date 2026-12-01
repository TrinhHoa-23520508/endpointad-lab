import { useEffect, useRef, useState } from 'react';
import type { EventsMessage } from '@/api/types';
import { LIVE_CHART_MAX_POINTS } from '@/lib/constants';
import { useTopic } from '@/realtime/RealtimeContext';
import type { RatePoint } from './EventRateChart';

/** Gom /topic/events theo giây (render 1 lần/giây thay vì mỗi thông điệp) */
export function useEventRate(scenario: string | null, active: boolean): RatePoint[] {
  const [points, setPoints] = useState<RatePoint[]>([]);
  const acc = useRef({ events: 0, anomalies: 0 });

  useTopic<EventsMessage>(scenario ? '/topic/events' : null, (msg) => {
    for (const e of msg.batch) {
      if (e.scenario !== scenario && e.scenario !== 'LIVE') continue;
      acc.current.events += 1;
      if (e.isAnomaly) acc.current.anomalies += 1;
    }
  });

  useEffect(() => {
    setPoints([]);
    acc.current = { events: 0, anomalies: 0 };
  }, [scenario]);

  useEffect(() => {
    if (!active) return;
    const id = setInterval(() => {
      const { events, anomalies } = acc.current;
      acc.current = { events: 0, anomalies: 0 };
      setPoints((prev) => [...prev, { t: Date.now(), events, anomalies }].slice(-LIVE_CHART_MAX_POINTS));
    }, 1000);
    return () => clearInterval(id);
  }, [active]);

  return points;
}
