import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { KeyRound, Lock, Unlock, UserPlus } from 'lucide-react';
import { useState } from 'react';
import { toast } from 'sonner';
import { adminApi } from '@/api/endpoints';
import type { AdminUser, Role } from '@/api/types';
import { useAuth } from '@/auth/AuthContext';
import { DataState } from '@/components/DataState';
import { TimeText } from '@/components/TimeText';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Dialog } from '@/components/ui/Dialog';
import { Field, Input, Select } from '@/components/ui/Field';

const ROLES: Role[] = ['VIEWER', 'ANALYST', 'ADMIN'];
const USERNAME_RE = /^[a-z0-9._-]{3,32}$/;

/** Bảng 7: mật khẩu 10–128 ký tự, có chữ và số */
export function validatePassword(p: string): string | null {
  if (p.length < 10 || p.length > 128) return 'Mật khẩu 10–128 ký tự';
  if (!/[A-Za-z]/.test(p) || !/\d/.test(p)) return 'Mật khẩu phải có cả chữ và số';
  return null;
}

function CreateUserDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const queryClient = useQueryClient();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [role, setRole] = useState<Role>('VIEWER');
  const userErr = username && !USERNAME_RE.test(username) ? '3–32 ký tự [a-z0-9._-]' : null;
  const pwErr = password ? validatePassword(password) : null;
  const create = useMutation({
    mutationFn: () => adminApi.createUser(username, password, role),
    onSuccess: () => {
      toast.success(`Đã tạo tài khoản ${username}.`);
      void queryClient.invalidateQueries({ queryKey: ['admin-users'] });
      setUsername('');
      setPassword('');
      onClose();
    },
  });
  return (
    <Dialog
      open={open}
      onOpenChange={(o) => !o && onClose()}
      title="Tạo tài khoản"
      footer={
        <>
          <Button onClick={onClose}>Hủy</Button>
          <Button variant="primary" disabled={!username || !password || !!userErr || !!pwErr || create.isPending} onClick={() => create.mutate()}>
            Tạo
          </Button>
        </>
      }
    >
      <div className="space-y-3">
        <Field label="Tên đăng nhập" htmlFor="nu-name" error={userErr}>
          <Input id="nu-name" value={username} onChange={(e) => setUsername(e.target.value.toLowerCase())} autoComplete="off" />
        </Field>
        <Field label="Mật khẩu" htmlFor="nu-pw" error={pwErr} hint="10–128 ký tự, có chữ và số">
          <Input id="nu-pw" type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="new-password" />
        </Field>
        <Field label="Vai trò" htmlFor="nu-role">
          <Select id="nu-role" value={role} onChange={(e) => setRole(e.target.value as Role)}>
            {ROLES.map((r) => (
              <option key={r}>{r}</option>
            ))}
          </Select>
        </Field>
      </div>
    </Dialog>
  );
}

function ResetPasswordDialog({ user, onClose }: { user: AdminUser | null; onClose: () => void }) {
  const [password, setPassword] = useState('');
  const err = password ? validatePassword(password) : null;
  const reset = useMutation({
    mutationFn: () => adminApi.updateUser(user!.id, { password }),
    onSuccess: () => {
      toast.success('Đã đặt lại mật khẩu.');
      setPassword('');
      onClose();
    },
  });
  return (
    <Dialog
      open={!!user}
      onOpenChange={(o) => !o && onClose()}
      title={`Đặt lại mật khẩu – ${user?.username ?? ''}`}
      footer={
        <>
          <Button onClick={onClose}>Hủy</Button>
          <Button variant="primary" disabled={!password || !!err || reset.isPending} onClick={() => reset.mutate()}>
            Lưu
          </Button>
        </>
      }
    >
      <Field label="Mật khẩu mới" htmlFor="rp-pw" error={err} hint="10–128 ký tự, có chữ và số">
        <Input id="rp-pw" type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="new-password" />
      </Field>
    </Dialog>
  );
}

export function UsersPanel() {
  const { user: me } = useAuth();
  const queryClient = useQueryClient();
  const users = useQuery({ queryKey: ['admin-users'], queryFn: adminApi.users });
  const [creating, setCreating] = useState(false);
  const [resetting, setResetting] = useState<AdminUser | null>(null);
  const update = useMutation({
    mutationFn: (v: { id: string; patch: Parameters<typeof adminApi.updateUser>[1] }) => adminApi.updateUser(v.id, v.patch),
    onSuccess: () => {
      toast.success('Đã cập nhật tài khoản.');
      void queryClient.invalidateQueries({ queryKey: ['admin-users'] });
    },
  });

  return (
    <div>
      <div className="flex justify-end p-3">
        <Button variant="primary" size="sm" onClick={() => setCreating(true)}>
          <UserPlus size={14} aria-hidden /> Tạo tài khoản
        </Button>
      </div>
      <DataState isLoading={users.isLoading} error={users.error} onRetry={() => void users.refetch()} isEmpty={users.data?.length === 0}>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[760px] text-sm">
            <thead className="border-y border-border text-left text-xs text-muted">
              <tr>
                <th className="px-3 py-2">Tài khoản</th>
                <th className="px-3 py-2">Vai trò</th>
                <th className="px-3 py-2">Trạng thái</th>
                <th className="px-3 py-2">Tạo lúc</th>
                <th className="px-3 py-2 text-right">Thao tác</th>
              </tr>
            </thead>
            <tbody>
              {users.data?.map((u) => {
                const self = u.id === me?.id;
                return (
                  <tr key={u.id} className="border-b border-border/60">
                    <td className="px-3 py-2 font-medium">
                      {u.username} {self && <Badge>bạn</Badge>}
                    </td>
                    <td className="px-3 py-2">
                      <label htmlFor={`role-${u.id}`} className="sr-only">
                        Vai trò của {u.username}
                      </label>
                      <Select
                        id={`role-${u.id}`}
                        value={u.role}
                        disabled={self || update.isPending}
                        onChange={(e) => update.mutate({ id: u.id, patch: { role: e.target.value as Role } })}
                        className="h-8 text-xs"
                      >
                        {ROLES.map((r) => (
                          <option key={r}>{r}</option>
                        ))}
                      </Select>
                    </td>
                    <td className="px-3 py-2">
                      <div className="flex flex-wrap gap-1">
                        {u.enabled ? <Badge tone="success">Hoạt động</Badge> : <Badge tone="neutral">Đã khóa (vô hiệu)</Badge>}
                        {u.locked && (
                          <Badge tone="danger">
                            Tạm khóa{u.lockedUntil ? ' đến ' : ''}
                            {u.lockedUntil && <TimeText iso={u.lockedUntil} withSeconds={false} />}
                          </Badge>
                        )}
                      </div>
                    </td>
                    <td className="px-3 py-2 text-xs">
                      <TimeText iso={u.createdAt} withSeconds={false} />
                    </td>
                    <td className="px-3 py-2">
                      <div className="flex justify-end gap-1">
                        {u.locked && (
                          <Button size="sm" variant="ghost" onClick={() => update.mutate({ id: u.id, patch: { unlock: true } })}>
                            <Unlock size={14} aria-hidden /> Mở khóa
                          </Button>
                        )}
                        <Button
                          size="sm"
                          variant="ghost"
                          disabled={self}
                          title={self ? 'Không thể tự khóa tài khoản của mình' : undefined}
                          onClick={() => update.mutate({ id: u.id, patch: { enabled: !u.enabled } })}
                        >
                          {u.enabled ? <Lock size={14} aria-hidden /> : <Unlock size={14} aria-hidden />}
                          {u.enabled ? 'Khóa' : 'Kích hoạt'}
                        </Button>
                        <Button size="sm" variant="ghost" onClick={() => setResetting(u)}>
                          <KeyRound size={14} aria-hidden /> Đặt lại MK
                        </Button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </DataState>
      <CreateUserDialog open={creating} onClose={() => setCreating(false)} />
      <ResetPasswordDialog user={resetting} onClose={() => setResetting(null)} />
    </div>
  );
}
