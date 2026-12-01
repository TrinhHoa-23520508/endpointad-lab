import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { Severity } from '@/api/types';
import { SeverityBadge } from './SeverityBadge';

const CASES: [Severity, string, string][] = [
  ['CRITICAL', 'Nghiêm trọng', 'bg-sev-critical'],
  ['HIGH', 'Cao', 'bg-sev-high'],
  ['MEDIUM', 'Trung bình', 'bg-sev-medium'],
  ['LOW', 'Thấp', 'bg-sev-low'],
];

describe('SeverityBadge', () => {
  it.each(CASES)('%s hiển thị chữ "%s" và màu riêng (không chỉ màu)', (severity, label, dotClass) => {
    const { container } = render(<SeverityBadge severity={severity} />);
    const badge = screen.getByText(label);
    expect(badge).toBeVisible();
    expect(badge).toHaveAttribute('data-severity', severity);
    expect(container.querySelector(`.${dotClass}`)).not.toBeNull();
  });

  it('mỗi mức độ có màu khác nhau', () => {
    const classes = CASES.map(([s]) => render(<SeverityBadge severity={s} />).container.firstElementChild!.className);
    expect(new Set(classes).size).toBe(4);
  });
});
