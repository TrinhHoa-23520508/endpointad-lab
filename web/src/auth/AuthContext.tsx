import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { configureAuthHandlers, refreshSession, setAccessToken } from '@/api/client';
import { authApi } from '@/api/endpoints';
import type { Role, User } from '@/api/types';

type AuthStatus = 'loading' | 'authenticated' | 'anonymous';

interface AuthContextValue {
  user: User | null;
  status: AuthStatus;
  login: (username: string, password: string) => Promise<User>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [status, setStatus] = useState<AuthStatus>('loading');

  useEffect(() => {
    configureAuthHandlers({
      onSessionExpired: () => {
        setAccessToken(null);
        setUser(null);
        setStatus('anonymous');
      },
      onRefreshed: (u) => {
        setUser(u);
        setStatus('authenticated');
      },
    });
    let cancelled = false;
    refreshSession().then((res) => {
      if (cancelled) return;
      setUser(res?.user ?? null);
      setStatus(res ? 'authenticated' : 'anonymous');
    });
    return () => {
      cancelled = true;
    };
  }, []);

  const login = useCallback(async (username: string, password: string) => {
    const res = await authApi.login(username, password);
    setAccessToken(res.accessToken);
    setUser(res.user);
    setStatus('authenticated');
    return res.user;
  }, []);

  const logout = useCallback(async () => {
    try {
      await authApi.logout();
    } finally {
      setAccessToken(null);
      setUser(null);
      setStatus('anonymous');
    }
  }, []);

  const value = useMemo(() => ({ user, status, login, logout }), [user, status, login, logout]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth phải nằm trong AuthProvider');
  return ctx;
}

const RANK: Record<Role, number> = { VIEWER: 1, ANALYST: 2, ADMIN: 3 };

export function hasRole(user: User | null, min: Role): boolean {
  return !!user && RANK[user.role] >= RANK[min];
}

export function useHasRole(min: Role): boolean {
  return hasRole(useAuth().user, min);
}
