import * as RT from '@radix-ui/react-tooltip';
import type { ReactNode } from 'react';

interface TooltipProps {
  content: ReactNode;
  children: ReactNode;
  side?: 'top' | 'bottom' | 'left' | 'right';
}

/** Trigger luôn là phần tử con (asChild) – con phải focus được nếu cần tiếp cận bằng bàn phím */
export function Tooltip({ content, children, side = 'top' }: TooltipProps) {
  return (
    <RT.Root delayDuration={200}>
      <RT.Trigger asChild>{children}</RT.Trigger>
      <RT.Portal>
        <RT.Content
          side={side}
          sideOffset={4}
          className="z-[100] max-w-xs rounded border border-border bg-elevated px-2 py-1 text-xs text-fg shadow-lg"
        >
          {content}
        </RT.Content>
      </RT.Portal>
    </RT.Root>
  );
}

export const TooltipProvider = RT.Provider;
