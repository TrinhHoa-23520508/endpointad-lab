import * as RD from '@radix-ui/react-dialog';
import { X } from 'lucide-react';
import type { ReactNode } from 'react';
import { cn } from '@/lib/cn';

interface DialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: ReactNode;
  description?: ReactNode;
  children: ReactNode;
  footer?: ReactNode;
  className?: string;
}

export function Dialog({ open, onOpenChange, title, description, children, footer, className }: DialogProps) {
  return (
    <RD.Root open={open} onOpenChange={onOpenChange}>
      <RD.Portal>
        <RD.Overlay className="fixed inset-0 z-50 bg-black/60" />
        <RD.Content
          className={cn(
            'fixed left-1/2 top-1/2 z-50 w-[min(520px,calc(100vw-32px))] -translate-x-1/2 -translate-y-1/2',
            'rounded-lg border border-border bg-surface shadow-2xl',
            className,
          )}
        >
          <div className="flex items-start justify-between border-b border-border px-4 py-3">
            <div>
              <RD.Title className="text-base font-semibold">{title}</RD.Title>
              {description ? (
                <RD.Description className="mt-0.5 text-xs text-muted">{description}</RD.Description>
              ) : (
                <RD.Description className="sr-only">{title}</RD.Description>
              )}
            </div>
            <RD.Close className="rounded p-1 text-muted hover:bg-elevated" aria-label="Đóng">
              <X size={16} />
            </RD.Close>
          </div>
          <div className="max-h-[70vh] overflow-auto p-4">{children}</div>
          {footer && <div className="flex justify-end gap-2 border-t border-border px-4 py-3">{footer}</div>}
        </RD.Content>
      </RD.Portal>
    </RD.Root>
  );
}

interface DrawerProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: ReactNode;
  description?: ReactNode;
  children: ReactNode;
}

export function Drawer({ open, onOpenChange, title, description, children }: DrawerProps) {
  return (
    <RD.Root open={open} onOpenChange={onOpenChange}>
      <RD.Portal>
        <RD.Overlay className="fixed inset-0 z-40 bg-black/50" />
        <RD.Content className="fixed inset-y-0 right-0 z-40 flex w-[min(920px,100vw)] flex-col border-l border-border bg-bg shadow-2xl">
          <div className="flex items-start justify-between gap-3 border-b border-border bg-surface px-5 py-3">
            <div className="min-w-0">
              <RD.Title className="truncate text-base font-semibold">{title}</RD.Title>
              <RD.Description className={description ? 'mt-0.5 text-xs text-muted' : 'sr-only'}>
                {description ?? title}
              </RD.Description>
            </div>
            <RD.Close className="rounded p-1.5 text-muted hover:bg-elevated" aria-label="Đóng chi tiết">
              <X size={18} />
            </RD.Close>
          </div>
          <div className="flex-1 overflow-y-auto scrollbar-thin">{children}</div>
        </RD.Content>
      </RD.Portal>
    </RD.Root>
  );
}
