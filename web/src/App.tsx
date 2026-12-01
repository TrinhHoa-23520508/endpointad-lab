import { MutationCache, QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { lazy, Suspense } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { Toaster, toast } from 'sonner';
import { ApiError, describeError } from '@/api/errors';
import { AuthProvider } from '@/auth/AuthContext';
import { RequireAuth, RequireRole } from '@/auth/RouteGuards';
import { TooltipProvider } from '@/components/ui/Tooltip';
import { AppLayout } from '@/layout/AppLayout';
import { RealtimeProvider } from '@/realtime/RealtimeContext';
import { ThemeProvider, useTheme } from '@/theme/ThemeContext';

const LoginPage = lazy(() => import('@/pages/LoginPage'));
const OverviewPage = lazy(() => import('@/pages/OverviewPage'));
const AlertsPage = lazy(() => import('@/pages/AlertsPage'));
const HostsPage = lazy(() => import('@/pages/HostsPage'));
const HostDetailPage = lazy(() => import('@/pages/HostDetailPage'));
const ModelsPage = lazy(() => import('@/pages/ModelsPage'));
const AttackPage = lazy(() => import('@/pages/AttackPage'));
const ReplayPage = lazy(() => import('@/pages/ReplayPage'));
const UploadPage = lazy(() => import('@/pages/UploadPage'));
const BenchmarkPage = lazy(() => import('@/pages/BenchmarkPage'));
const AdminPage = lazy(() => import('@/pages/AdminPage'));
const AboutPage = lazy(() => import('@/pages/AboutPage'));

function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 15_000,
        refetchOnWindowFocus: false,
        retry: (count, err) => !(err instanceof ApiError && err.status >= 400 && err.status < 500) && count < 2,
      },
    },
    mutationCache: new MutationCache({
      onError: (err, _vars, _ctx, mutation) => {
        if (mutation.meta?.silent) return;
        toast.error(describeError(err));
      },
    }),
  });
}

const queryClient = createQueryClient();

function ThemedToaster() {
  const { resolved } = useTheme();
  return <Toaster theme={resolved} richColors closeButton position="bottom-right" />;
}

export default function App() {
  return (
    <ThemeProvider>
      <QueryClientProvider client={queryClient}>
        <TooltipProvider>
          <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
            <AuthProvider>
              <RealtimeProvider>
                <Suspense fallback={null}>
                  <Routes>
                    <Route path="/login" element={<LoginPage />} />
                    <Route
                      element={
                        <RequireAuth>
                          <AppLayout />
                        </RequireAuth>
                      }
                    >
                      <Route index element={<OverviewPage />} />
                      <Route path="alerts" element={<AlertsPage />} />
                      <Route path="hosts" element={<HostsPage />} />
                      <Route path="hosts/:hostId" element={<HostDetailPage />} />
                      <Route path="models" element={<ModelsPage />} />
                      <Route path="attack" element={<AttackPage />} />
                      <Route
                        path="replay"
                        element={
                          <RequireRole role="ANALYST">
                            <ReplayPage />
                          </RequireRole>
                        }
                      />
                      <Route
                        path="upload"
                        element={
                          <RequireRole role="ANALYST">
                            <UploadPage />
                          </RequireRole>
                        }
                      />
                      <Route path="benchmark" element={<BenchmarkPage />} />
                      <Route
                        path="admin"
                        element={
                          <RequireRole role="ADMIN">
                            <AdminPage />
                          </RequireRole>
                        }
                      />
                      <Route path="about" element={<AboutPage />} />
                      <Route path="*" element={<Navigate to="/" replace />} />
                    </Route>
                  </Routes>
                </Suspense>
              </RealtimeProvider>
            </AuthProvider>
          </BrowserRouter>
          <ThemedToaster />
        </TooltipProvider>
      </QueryClientProvider>
    </ThemeProvider>
  );
}
