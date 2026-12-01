import { formatTs, formatUtc } from '@/lib/format';
import { Tooltip } from './ui/Tooltip';

/** Thời gian UTC+07:00, tooltip giá trị UTC */
export function TimeText({ iso, withSeconds = true }: { iso: string | null | undefined; withSeconds?: boolean }) {
  if (!iso) return <span className="text-muted">—</span>;
  return (
    <Tooltip content={formatUtc(iso)}>
      <time dateTime={iso} tabIndex={0} className="whitespace-nowrap tabular-nums">
        {formatTs(iso, withSeconds)}
      </time>
    </Tooltip>
  );
}
