import { describe, expect, it } from 'vitest';
import { formatPercent, formatScore, formatTs, formatUtc, isoToVnInput, mitreUrl, vnInputToIso } from './format';

describe('định dạng thời gian UTC+07:00', () => {
  it('cộng 7 giờ so với UTC', () => {
    expect(formatTs('2026-11-20T09:14:03.120Z')).toBe('20/11/2026 16:14:03');
  });

  it('qua ngày khi giờ UTC ≥ 17', () => {
    expect(formatTs('2026-12-31T18:30:00Z')).toBe('01/01/2027 01:30:00');
  });

  it('có thể bỏ giây', () => {
    expect(formatTs('2026-11-20T09:14:03Z', false)).toBe('20/11/2026 16:14');
  });

  it('tooltip UTC giữ nguyên giờ gốc', () => {
    expect(formatUtc('2026-11-20T09:14:03.120Z')).toBe('2026-11-20 09:14:03 UTC');
  });

  it('giá trị rỗng/sai hiển thị gạch ngang', () => {
    expect(formatTs(null)).toBe('—');
    expect(formatTs('không-phải-ngày')).toBe('—');
  });

  it('ô nhập giờ VN ↔ ISO UTC khứ hồi', () => {
    expect(isoToVnInput('2026-11-20T09:14:00Z')).toBe('2026-11-20T16:14');
    expect(vnInputToIso('2026-11-20T16:14')).toBe('2026-11-20T09:14:00.000Z');
    expect(vnInputToIso('rác')).toBeNull();
  });
});

describe('định dạng số', () => {
  it('điểm 4 chữ số, phần trăm, giá trị thiếu', () => {
    expect(formatScore(0.97123)).toBe('0.9712');
    expect(formatPercent(0.1234)).toBe('12.3%');
    expect(formatScore(null)).toBe('—');
  });

  it('liên kết MITRE cho sub-technique', () => {
    expect(mitreUrl('T1003.001')).toBe('https://attack.mitre.org/techniques/T1003/001/');
    expect(mitreUrl('T1210')).toBe('https://attack.mitre.org/techniques/T1210/');
  });
});
