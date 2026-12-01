import { describe, expect, it } from 'vitest';
import { allowedAlertTransitions, batchTransitions, canTransitionAlert, isNoteRequired, isTerminalAlertStatus } from './alertStateMachine';

describe('máy trạng thái Alert (SRS §6.1)', () => {
  it('NEW → ACK/RESOLVED/FALSE_POSITIVE', () => {
    expect(allowedAlertTransitions('NEW')).toEqual(['ACKNOWLEDGED', 'RESOLVED', 'FALSE_POSITIVE']);
  });

  it('ACKNOWLEDGED không quay lại NEW, không xác nhận lại', () => {
    expect(allowedAlertTransitions('ACKNOWLEDGED')).toEqual(['RESOLVED', 'FALSE_POSITIVE']);
    expect(canTransitionAlert('ACKNOWLEDGED', 'NEW')).toBe(false);
  });

  it('RESOLVED và FALSE_POSITIVE là trạng thái cuối', () => {
    expect(isTerminalAlertStatus('RESOLVED')).toBe(true);
    expect(isTerminalAlertStatus('FALSE_POSITIVE')).toBe(true);
    expect(canTransitionAlert('RESOLVED', 'NEW')).toBe(false);
    expect(allowedAlertTransitions('FALSE_POSITIVE')).toEqual([]);
  });

  it('ghi chú bắt buộc chỉ với FALSE_POSITIVE', () => {
    expect(isNoteRequired('FALSE_POSITIVE')).toBe(true);
    expect(isNoteRequired('RESOLVED')).toBe(false);
  });

  it('hàng loạt: nút theo hợp các chuyển hợp lệ, rỗng khi tất cả đã đóng', () => {
    expect(batchTransitions(['ACKNOWLEDGED', 'RESOLVED'])).toEqual(['RESOLVED', 'FALSE_POSITIVE']);
    expect(batchTransitions(['RESOLVED', 'FALSE_POSITIVE'])).toEqual([]);
    expect(batchTransitions([])).toEqual([]);
  });
});
