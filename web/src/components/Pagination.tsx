import { ChevronLeft, ChevronRight } from 'lucide-react';
import { PAGE_SIZES } from '@/lib/constants';
import { formatInt } from '@/lib/format';
import { Button } from './ui/Button';
import { Select } from './ui/Field';

interface PaginationProps {
  page: number;
  size: number;
  totalElements: number;
  totalPages: number;
  onPageChange: (page: number) => void;
  onSizeChange?: (size: number) => void;
}

export function Pagination({ page, size, totalElements, totalPages, onPageChange, onSizeChange }: PaginationProps) {
  const start = totalElements === 0 ? 0 : page * size + 1;
  const end = Math.min((page + 1) * size, totalElements);
  return (
    <nav aria-label="Phân trang" className="flex flex-wrap items-center justify-between gap-2 px-4 py-2 text-xs text-muted">
      <span>
        {formatInt(start)}–{formatInt(end)} / {formatInt(totalElements)}
      </span>
      <div className="flex items-center gap-2">
        {onSizeChange && (
          <label className="flex items-center gap-1">
            Số dòng
            <Select value={size} onChange={(e) => onSizeChange(Number(e.target.value))} className="h-8 text-xs">
              {PAGE_SIZES.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </Select>
          </label>
        )}
        <Button size="icon" variant="ghost" disabled={page <= 0} onClick={() => onPageChange(page - 1)} aria-label="Trang trước">
          <ChevronLeft size={16} />
        </Button>
        <span className="tabular-nums">
          Trang {page + 1} / {Math.max(totalPages, 1)}
        </span>
        <Button
          size="icon"
          variant="ghost"
          disabled={page + 1 >= totalPages}
          onClick={() => onPageChange(page + 1)}
          aria-label="Trang sau"
        >
          <ChevronRight size={16} />
        </Button>
      </div>
    </nav>
  );
}
