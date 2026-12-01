import { Info } from 'lucide-react';
import { naReasonText } from '@/lib/constants';
import { Tooltip } from './ui/Tooltip';

/** BR-14: giá trị không tính được hiển thị N/A kèm lý do, không bao giờ thay bằng 0 */
export function NaValue({ reason }: { reason?: string | null }) {
  const text = naReasonText(reason);
  return (
    <Tooltip content={text}>
      <span tabIndex={0} className="inline-flex cursor-help items-center gap-1 text-muted" aria-label={`N/A: ${text}`}>
        N/A
        <Info size={12} aria-hidden />
      </span>
    </Tooltip>
  );
}
