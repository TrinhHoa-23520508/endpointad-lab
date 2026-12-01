import { describe, expect, it } from 'vitest';
import { validatePassword } from './UsersPanel';
import { validateSettings } from './SettingsPanel';

describe('validateSettings (FR-SET-001)', () => {
  it('mặc định hợp lệ', () => {
    expect(validateSettings({ b1: '0.25', b2: '0.5', b3: '0.75', groupingWindowSeconds: '60' })).toEqual({});
  });

  it('bắt buộc 0 < b1 < b2 < b3 < 1 và gom 10–600', () => {
    const e = validateSettings({ b1: '0.5', b2: '0.4', b3: '1', groupingWindowSeconds: '5' });
    expect(Object.keys(e).sort()).toEqual(['b2', 'b3', 'groupingWindowSeconds']);
  });
});

describe('validatePassword', () => {
  it('10–128 ký tự, có chữ và số', () => {
    expect(validatePassword('short1')).not.toBeNull();
    expect(validatePassword('onlyletterslong')).not.toBeNull();
    expect(validatePassword('Abcdefgh12')).toBeNull();
  });
});
