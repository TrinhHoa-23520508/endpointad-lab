import type { Severity } from '@/api/types';
import { SEVERITY_LABEL } from '@/lib/constants';
import { cn } from '@/lib/cn';

export const SEVERITY_STYLE: Record<Severity, { badge: string; dot: string }> = {
  CRITICAL: {
    badge: 'border-sev-critical/60 bg-sev-critical/15 text-[rgb(var(--sev-critical-text))]',
    dot: 'bg-sev-critical',
  },
  HIGH: { badge: 'border-sev-high/60 bg-sev-high/15 text-[rgb(var(--sev-high-text))]', dot: 'bg-sev-high' },
  MEDIUM: { badge: 'border-sev-medium/60 bg-sev-medium/15 text-[rgb(var(--sev-medium-text))]', dot: 'bg-sev-medium' },
  LOW: { badge: 'border-sev-low/60 bg-sev-low/15 text-[rgb(var(--sev-low-text))]', dot: 'bg-sev-low' },
};

/** Mức độ luôn có màu + chữ (NFR-USB-002) */
export function SeverityBadge({ severity, className }: { severity: Severity; className?: string }) {
  const style = SEVERITY_STYLE[severity];
  return (
    <span
      data-severity={severity}
      className={cn(
        'inline-flex items-center gap-1.5 whitespace-nowrap rounded border px-1.5 py-0.5 text-xs font-semibold',
        style.badge,
        className,
      )}
    >
      <span aria-hidden className={cn('h-2 w-2 rounded-full', style.dot)} />
      {SEVERITY_LABEL[severity]}
    </span>
  );
}
