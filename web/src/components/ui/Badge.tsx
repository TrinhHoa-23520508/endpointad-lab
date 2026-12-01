import type { HTMLAttributes } from 'react';
import { cn } from '@/lib/cn';

type Tone = 'neutral' | 'info' | 'success' | 'warning' | 'danger';

const TONES: Record<Tone, string> = {
  neutral: 'border-border bg-elevated text-fg',
  info: 'border-primary/40 bg-primary/10 text-fg',
  success: 'border-success/50 bg-success/10 text-fg',
  warning: 'border-warning/60 bg-warning/10 text-fg',
  danger: 'border-danger/60 bg-danger/10 text-fg',
};

export function Badge({ tone = 'neutral', className, ...props }: HTMLAttributes<HTMLSpanElement> & { tone?: Tone }) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 whitespace-nowrap rounded border px-1.5 py-0.5 text-xs font-medium',
        TONES[tone],
        className,
      )}
      {...props}
    />
  );
}
