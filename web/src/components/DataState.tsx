import { AlertTriangle, Inbox, RefreshCw } from 'lucide-react';
import type { ReactNode } from 'react';
import { describeError } from '@/api/errors';
import { Button } from './ui/Button';
import { Skeleton } from './ui/Skeleton';

interface DataStateProps {
  isLoading: boolean;
  error: unknown;
  isEmpty?: boolean;
  emptyTitle?: string;
  emptyHint?: ReactNode;
  onRetry?: () => void;
  skeleton?: ReactNode;
  children: ReactNode;
}

/** Ba trạng thái bắt buộc của mọi khối dữ liệu: đang tải / lỗi / rỗng có hướng dẫn */
export function DataState({
  isLoading,
  error,
  isEmpty,
  emptyTitle = 'Chưa có dữ liệu',
  emptyHint,
  onRetry,
  skeleton,
  children,
}: DataStateProps) {
  if (isLoading) {
    return (
      <div role="status" aria-label="Đang tải">
        {skeleton ?? (
          <div className="space-y-2">
            <Skeleton className="h-4 w-3/4" />
            <Skeleton className="h-4 w-1/2" />
            <Skeleton className="h-24 w-full" />
          </div>
        )}
        <span className="sr-only">Đang tải…</span>
      </div>
    );
  }
  if (error) {
    return (
      <div role="alert" className="flex flex-col items-center gap-2 py-8 text-center">
        <AlertTriangle className="text-danger" size={24} aria-hidden />
        <p className="text-sm">{describeError(error)}</p>
        {onRetry && (
          <Button size="sm" onClick={onRetry}>
            <RefreshCw size={14} aria-hidden /> Thử lại
          </Button>
        )}
      </div>
    );
  }
  if (isEmpty) {
    return (
      <div className="flex flex-col items-center gap-1 py-8 text-center text-muted">
        <Inbox size={24} aria-hidden />
        <p className="text-sm font-medium text-fg">{emptyTitle}</p>
        {emptyHint && <div className="max-w-md text-xs">{emptyHint}</div>}
      </div>
    );
  }
  return <>{children}</>;
}
