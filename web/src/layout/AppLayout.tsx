import { FlaskConical, X } from 'lucide-react';
import { Suspense, useState } from 'react';
import { NavLink, Outlet, useLocation } from 'react-router-dom';
import { hasRole, useAuth } from '@/auth/AuthContext';
import { Skeleton } from '@/components/ui/Skeleton';
import { getLastScope, scopeSearch } from '@/hooks/useScope';
import { useSystemStatus } from '@/hooks/useSystemStatus';
import { cn } from '@/lib/cn';
import { BRAND_ICON, NAV_ITEMS } from './navItems';
import { TopBar } from './TopBar';

function SyntheticBanner() {
  const { data } = useSystemStatus();
  if (!data?.synthetic) return null;
  return (
    <div role="note" className="flex items-center justify-center gap-2 bg-warning/15 px-4 py-1.5 text-center text-xs font-semibold text-fg">
      <FlaskConical size={14} aria-hidden className="text-warning" />
      DỮ LIỆU DEMO TỔNG HỢP – artifact đang hoạt động ({data.activeRunId ?? '—'}) không phải dữ liệu thật
    </div>
  );
}

function Sidebar({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { user } = useAuth();
  useLocation();
  const Brand = BRAND_ICON;
  const search = scopeSearch(getLastScope());
  return (
    <>
      {open && <div className="fixed inset-0 z-40 bg-black/50 lg:hidden" onClick={onClose} aria-hidden />}
      <aside
        className={cn(
          'fixed inset-y-0 left-0 z-50 flex w-60 flex-col border-r border-border bg-surface transition-transform lg:sticky lg:top-0 lg:h-screen lg:translate-x-0',
          open ? 'translate-x-0' : '-translate-x-full',
        )}
        aria-label="Điều hướng chính"
      >
        <div className="flex h-14 items-center gap-2 border-b border-border px-4">
          <Brand className="text-primary" size={20} aria-hidden />
          <div className="leading-tight">
            <div className="text-sm font-semibold">EndpointAD Lab</div>
            <div className="text-[11px] text-muted">Phát hiện bất thường endpoint</div>
          </div>
          <button className="ml-auto rounded p-1 lg:hidden" onClick={onClose} aria-label="Đóng menu">
            <X size={16} />
          </button>
        </div>
        <nav className="flex-1 overflow-y-auto p-2">
          <ul className="space-y-0.5">
            {NAV_ITEMS.filter((n) => hasRole(user, n.minRole)).map((n) => (
              <li key={n.to}>
                <NavLink
                  to={{ pathname: n.to, search }}
                  end={n.to === '/'}
                  onClick={onClose}
                  className={({ isActive }) =>
                    cn(
                      'flex items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors',
                      isActive ? 'bg-primary/15 font-medium text-fg ring-1 ring-primary/30' : 'text-muted hover:bg-elevated hover:text-fg',
                    )
                  }
                >
                  <n.icon size={16} aria-hidden />
                  {n.label}
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>
        <div className="border-t border-border p-3 text-[11px] text-muted">
          Đồ án UIT · MVP v0.1
        </div>
      </aside>
    </>
  );
}

function PageFallback() {
  return (
    <div className="space-y-3" role="status" aria-label="Đang tải trang">
      <Skeleton className="h-7 w-64" />
      <Skeleton className="h-28 w-full" />
      <Skeleton className="h-64 w-full" />
    </div>
  );
}

export function AppLayout() {
  const [menuOpen, setMenuOpen] = useState(false);
  return (
    <div className="flex min-h-screen">
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-2 focus:top-2 focus:z-[200] focus:rounded focus:bg-surface focus:p-2">
        Bỏ qua tới nội dung
      </a>
      <Sidebar open={menuOpen} onClose={() => setMenuOpen(false)} />
      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar onMenu={() => setMenuOpen(true)} />
        <SyntheticBanner />
        <main id="main" className="min-w-0 flex-1 p-4 sm:p-6">
          <Suspense fallback={<PageFallback />}>
            <Outlet />
          </Suspense>
        </main>
      </div>
    </div>
  );
}
