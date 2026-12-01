import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { useAuth } from '@/auth/AuthContext';
import { createRealtimeClient } from './factory';
import type { ConnectionStatus, RealtimeClient } from './types';

interface RealtimeContextValue {
  client: RealtimeClient | null;
  status: ConnectionStatus;
}

const RealtimeContext = createContext<RealtimeContextValue>({ client: null, status: 'idle' });

export function RealtimeProvider({ children }: { children: ReactNode }) {
  const { status: authStatus } = useAuth();
  const queryClient = useQueryClient();
  const [client, setClient] = useState<RealtimeClient | null>(null);
  const [status, setStatus] = useState<ConnectionStatus>('idle');

  useEffect(() => {
    if (authStatus !== 'authenticated') return;
    const c = createRealtimeClient();
    const offStatus = c.onStatusChange(setStatus);
    const offReconnect = c.onReconnected(() => {
      void queryClient.invalidateQueries();
    });
    c.start();
    setClient(c);
    return () => {
      offStatus();
      offReconnect();
      c.stop();
      setClient(null);
      setStatus('idle');
    };
  }, [authStatus, queryClient]);

  return <RealtimeContext.Provider value={{ client, status }}>{children}</RealtimeContext.Provider>;
}

export function useRealtimeStatus(): ConnectionStatus {
  return useContext(RealtimeContext).status;
}

/** Đăng ký một topic STOMP; handler mới nhất luôn được dùng (không đăng ký lại khi render) */
export function useTopic<T>(topic: string | null, handler: (body: T) => void): void {
  const { client } = useContext(RealtimeContext);
  const ref = useRef(handler);
  ref.current = handler;
  useEffect(() => {
    if (!client || !topic) return;
    return client.subscribe(topic, (body) => ref.current(body as T));
  }, [client, topic]);
}
