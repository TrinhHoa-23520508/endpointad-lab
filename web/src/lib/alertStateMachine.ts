import type { AlertStatus } from '@/api/types';

/** SRS §3.16 – máy trạng thái Alert. RESOLVED/FALSE_POSITIVE là trạng thái cuối. */
const TRANSITIONS: Record<AlertStatus, AlertStatus[]> = {
  NEW: ['ACKNOWLEDGED', 'RESOLVED', 'FALSE_POSITIVE'],
  ACKNOWLEDGED: ['RESOLVED', 'FALSE_POSITIVE'],
  RESOLVED: [],
  FALSE_POSITIVE: [],
};

export const TARGET_STATUSES: AlertStatus[] = ['ACKNOWLEDGED', 'RESOLVED', 'FALSE_POSITIVE'];

export function allowedAlertTransitions(from: AlertStatus): AlertStatus[] {
  return TRANSITIONS[from];
}

export function canTransitionAlert(from: AlertStatus, to: AlertStatus): boolean {
  return TRANSITIONS[from].includes(to);
}

export function isNoteRequired(to: AlertStatus): boolean {
  return to === 'FALSE_POSITIVE';
}

export function isTerminalAlertStatus(status: AlertStatus): boolean {
  return TRANSITIONS[status].length === 0;
}

/** Trạng thái đích mà ít nhất một cảnh báo được chọn có thể chuyển tới (hàng loạt) */
export function batchTransitions(statuses: AlertStatus[]): AlertStatus[] {
  return TARGET_STATUSES.filter((to) => statuses.some((s) => canTransitionAlert(s, to)));
}
