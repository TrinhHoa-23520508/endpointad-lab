import { Activity, LogIn } from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { Navigate, useLocation, useNavigate } from 'react-router-dom';
import { describeError } from '@/api/errors';
import { useAuth } from '@/auth/AuthContext';
import { Button } from '@/components/ui/Button';
import { Field, Input } from '@/components/ui/Field';

export default function LoginPage() {
  const { login, status } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: string } | null)?.from ?? '/';
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (status === 'authenticated') return <Navigate to={from} replace />;

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(username.trim(), password);
      navigate(from, { replace: true });
    } catch (err) {
      setError(describeError(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <main className="flex min-h-screen items-center justify-center bg-bg p-4">
      <div className="w-full max-w-sm rounded-xl border border-border bg-surface p-6 shadow-xl">
        <div className="mb-6 flex items-center gap-3">
          <div className="rounded-lg bg-primary/15 p-2">
            <Activity className="text-primary" aria-hidden />
          </div>
          <div>
            <h1 className="text-lg font-semibold">EndpointAD Lab</h1>
            <p className="text-xs text-muted">Phát hiện bất thường trong log endpoint</p>
          </div>
        </div>
        <form onSubmit={onSubmit} className="space-y-4" noValidate>
          <Field label="Tên đăng nhập" htmlFor="username">
            <Input
              id="username"
              autoComplete="username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
              autoFocus
            />
          </Field>
          <Field label="Mật khẩu" htmlFor="password">
            <Input
              id="password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </Field>
          {error && (
            <p role="alert" className="rounded border border-danger/50 bg-danger/10 px-3 py-2 text-sm">
              {error}
            </p>
          )}
          <Button type="submit" variant="primary" className="w-full" disabled={submitting || !username || !password}>
            <LogIn size={16} aria-hidden /> {submitting ? 'Đang đăng nhập…' : 'Đăng nhập'}
          </Button>
        </form>
        <p className="mt-4 text-center text-[11px] text-muted">Không hỗ trợ tự đăng ký – liên hệ quản trị viên để được cấp tài khoản.</p>
        {import.meta.env.VITE_USE_MOCKS === 'true' && (
          <p className="mt-2 rounded bg-elevated p-2 text-center text-[11px] text-muted">
            Chế độ mock: admin / analyst / viewer – mật khẩu bất kỳ ≥ 1 ký tự
          </p>
        )}
      </div>
    </main>
  );
}
