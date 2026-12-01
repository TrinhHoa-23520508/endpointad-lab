import { useSearchParams } from 'react-router-dom';
import { PageHeader } from '@/components/PageHeader';
import { Card } from '@/components/ui/Card';
import { Segmented } from '@/components/ui/Tabs';
import { AuditPanel } from '@/features/admin/AuditPanel';
import { ImportsPanel } from '@/features/admin/ImportsPanel';
import { SettingsPanel } from '@/features/admin/SettingsPanel';
import { UsersPanel } from '@/features/admin/UsersPanel';

type Tab = 'users' | 'imports' | 'settings' | 'audit';
const TABS: { value: Tab; label: string }[] = [
  { value: 'imports', label: 'Nạp artifact' },
  { value: 'users', label: 'Tài khoản' },
  { value: 'settings', label: 'Cài đặt mức độ' },
  { value: 'audit', label: 'Nhật ký audit' },
];

export default function AdminPage() {
  const [params, setParams] = useSearchParams();
  const raw = params.get('tab');
  const tab: Tab = TABS.some((t) => t.value === raw) ? (raw as Tab) : 'imports';
  const setTab = (t: Tab) =>
    setParams((prev) => {
      const p = new URLSearchParams(prev);
      p.set('tab', t);
      return p;
    });
  return (
    <div className="space-y-4">
      <PageHeader title="Quản trị" description="Chỉ ADMIN – mọi thao tác được ghi audit" actions={<Segmented label="Mục quản trị" value={tab} onChange={setTab} options={TABS} />} />
      {tab === 'imports' ? (
        <ImportsPanel />
      ) : (
        <Card>
          {tab === 'users' && <UsersPanel />}
          {tab === 'settings' && <SettingsPanel />}
          {tab === 'audit' && <AuditPanel />}
        </Card>
      )}
    </div>
  );
}
