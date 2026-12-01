import { CheckCircle2, CircleDot, Eye, XCircle } from 'lucide-react';
import type { AlertStatus } from '@/api/types';
import { STATUS_LABEL } from '@/lib/constants';
import { Badge } from './ui/Badge';

const ICON = { NEW: CircleDot, ACKNOWLEDGED: Eye, RESOLVED: CheckCircle2, FALSE_POSITIVE: XCircle };
const TONE = { NEW: 'info', ACKNOWLEDGED: 'warning', RESOLVED: 'success', FALSE_POSITIVE: 'neutral' } as const;

export function StatusBadge({ status }: { status: AlertStatus }) {
  const Icon = ICON[status];
  return (
    <Badge tone={TONE[status]}>
      <Icon size={12} aria-hidden />
      {STATUS_LABEL[status]}
    </Badge>
  );
}
