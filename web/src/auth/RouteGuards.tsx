import { ShieldAlert } from 'lucide-react';
import type { ReactNode } from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import type { Role } from '@/api/types';
import { Skeleton } from '@/components/ui/Skeleton';
import { hasRole, useAuth } from './AuthContext';

export function RequireAuth({ children }: { children: ReactNode }) {
  const { status } = useAuth();
  const location = useLocation();
  if (status === 'loading') {
    return (
      <div className="flex h-screen items-center justify-center" role="status" aria-label="Đang kiểm tra phiên đăng nhập">
        <Skeleton className="h-10 w-48" />
      </div>
    );
  }
  if (status === 'anonymous') {
    return <Navigate to="/login" replace state={{ from: `${location.pathname}${location.search}` }} />;
  }
  return <>{children}</>;
}

/** Ẩn trang theo vai trò ở giao diện; máy chủ vẫn kiểm tra quyền (403) */
export function RequireRole({ role, children }: { role: Role; children: ReactNode }) {
  const { user } = useAuth();
  if (!hasRole(user, role)) {
    return (
      <div className="flex flex-col items-center gap-2 py-16 text-center" role="alert">
        <ShieldAlert size={32} className="text-danger" aria-hidden />
        <h1 className="text-lg font-semibold">Không đủ quyền truy cập</h1>
        <p className="text-sm text-muted">Trang này yêu cầu vai trò {role === 'ADMIN' ? 'ADMIN' : 'ANALYST trở lên'}.</p>
      </div>
    );
  }
  return <>{children}</>;
}
