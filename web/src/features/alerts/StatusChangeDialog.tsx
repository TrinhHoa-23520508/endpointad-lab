import { useEffect, useState } from 'react';
import type { AlertStatus } from '@/api/types';
import { Button } from '@/components/ui/Button';
import { Dialog } from '@/components/ui/Dialog';
import { Field, Textarea } from '@/components/ui/Field';
import { isNoteRequired } from '@/lib/alertStateMachine';
import { NOTE_MAX_LENGTH, STATUS_ACTION_LABEL, STATUS_LABEL } from '@/lib/constants';

interface StatusChangeDialogProps {
  target: AlertStatus | null;
  count: number;
  pending: boolean;
  onCancel: () => void;
  onConfirm: (note: string) => void;
}

/** Ghi chú ≤ 500 ký tự; bắt buộc khi đánh dấu FALSE_POSITIVE (SRS §6.1) */
export function StatusChangeDialog({ target, count, pending, onCancel, onConfirm }: StatusChangeDialogProps) {
  const [note, setNote] = useState('');
  useEffect(() => setNote(''), [target]);
  if (!target) return null;
  const required = isNoteRequired(target);
  const invalid = (required && note.trim().length === 0) || note.length > NOTE_MAX_LENGTH;
  return (
    <Dialog
      open={!!target}
      onOpenChange={(o) => !o && onCancel()}
      title={`${STATUS_ACTION_LABEL[target]} ${count > 1 ? `${count} cảnh báo` : 'cảnh báo'}`}
      description={`Trạng thái mới: ${STATUS_LABEL[target]}. Thao tác được ghi vào nhật ký audit.`}
      footer={
        <>
          <Button onClick={onCancel}>Hủy</Button>
          <Button variant={target === 'FALSE_POSITIVE' ? 'danger' : 'primary'} disabled={invalid || pending} onClick={() => onConfirm(note.trim())}>
            {pending ? 'Đang lưu…' : 'Xác nhận'}
          </Button>
        </>
      }
    >
      <Field
        label={required ? 'Ghi chú (bắt buộc)' : 'Ghi chú (khuyến nghị)'}
        htmlFor="status-note"
        hint={`${note.length}/${NOTE_MAX_LENGTH} ký tự`}
        error={note.length > NOTE_MAX_LENGTH ? `Tối đa ${NOTE_MAX_LENGTH} ký tự` : required && !note.trim() ? 'Cần nhập lý do báo động giả' : undefined}
      >
        <Textarea
          id="status-note"
          value={note}
          onChange={(e) => setNote(e.target.value)}
          rows={4}
          aria-required={required}
          placeholder={required ? 'Vì sao đây là báo động giả?' : 'Mô tả xử lý…'}
        />
      </Field>
    </Dialog>
  );
}
