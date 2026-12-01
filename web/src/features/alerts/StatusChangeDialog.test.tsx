import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { StatusChangeDialog } from './StatusChangeDialog';

describe('StatusChangeDialog', () => {
  it('FALSE_POSITIVE: nút Xác nhận bị khóa tới khi nhập ghi chú', async () => {
    const onConfirm = vi.fn();
    render(<StatusChangeDialog target="FALSE_POSITIVE" count={1} pending={false} onCancel={vi.fn()} onConfirm={onConfirm} />);
    const confirm = screen.getByRole('button', { name: 'Xác nhận' });
    expect(confirm).toBeDisabled();
    await userEvent.type(screen.getByLabelText(/Ghi chú \(bắt buộc\)/), 'Cập nhật phần mềm hợp lệ');
    expect(confirm).toBeEnabled();
    await userEvent.click(confirm);
    expect(onConfirm).toHaveBeenCalledWith('Cập nhật phần mềm hợp lệ');
  });

  it('ACKNOWLEDGED: ghi chú không bắt buộc', () => {
    render(<StatusChangeDialog target="ACKNOWLEDGED" count={3} pending={false} onCancel={vi.fn()} onConfirm={vi.fn()} />);
    expect(screen.getByRole('button', { name: 'Xác nhận' })).toBeEnabled();
    expect(screen.getByText(/3 cảnh báo/)).toBeInTheDocument();
  });
});
