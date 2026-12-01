import type { AlertStatus, ScoreSource, Severity } from '@/api/types';

export const API_BASE = '/api/v1';
export const PAGE_SIZES = [20, 50, 100] as const;
export const DEFAULT_PAGE_SIZE = 20;
export const REPLAY_SPEEDS = [1, 10, 50, 100] as const;
export const BASE_SCENARIOS = ['T1', 'T2', 'T3', 'LIVE'] as const;
export const DEFAULT_SCENARIO = 'T1';
export const SEVERITIES: Severity[] = ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW'];
export const ALERT_STATUSES: AlertStatus[] = ['NEW', 'ACKNOWLEDGED', 'RESOLVED', 'FALSE_POSITIVE'];
export const SCORE_SOURCES: ScoreSource[] = ['ONLINE', 'PRECOMPUTED', 'UNSCORED'];
export const NOTE_MAX_LENGTH = 500;
export const BATCH_MAX = 100;
export const SEARCH_MAX_LENGTH = 200;
export const LOW_FAITHFULNESS = 0.6;
export const SYSTEM_STATUS_POLL_MS = 15_000;
export const UPLOAD_MAX_BYTES = 50 * 1024 * 1024;
export const LIVE_CHART_MAX_POINTS = 120;
export const MITRE_ATTACK_URL = 'https://attack.mitre.org/';

export const SEVERITY_LABEL: Record<Severity, string> = {
  CRITICAL: 'Nghiêm trọng',
  HIGH: 'Cao',
  MEDIUM: 'Trung bình',
  LOW: 'Thấp',
};

export const STATUS_LABEL: Record<AlertStatus, string> = {
  NEW: 'Mới',
  ACKNOWLEDGED: 'Đã xác nhận',
  RESOLVED: 'Đã xử lý',
  FALSE_POSITIVE: 'Báo động giả',
};

export const STATUS_ACTION_LABEL: Record<AlertStatus, string> = {
  NEW: 'Mới',
  ACKNOWLEDGED: 'Xác nhận',
  RESOLVED: 'Đóng (đã xử lý)',
  FALSE_POSITIVE: 'Báo động giả',
};

export const SCORE_SOURCE_LABEL: Record<ScoreSource, string> = {
  ONLINE: 'Trực tuyến',
  PRECOMPUTED: 'Tính sẵn',
  UNSCORED: 'Chưa chấm',
};

export const SCORE_SOURCE_HINT: Record<ScoreSource, string> = {
  ONLINE: 'Điểm do ML Service chấm trực tuyến',
  PRECOMPUTED: 'ML Service không phản hồi kịp – dùng điểm tính sẵn trong artifact',
  UNSCORED: 'Chưa có điểm (ML lỗi và không có điểm tính sẵn)',
};

export const SCENARIO_LABEL: Record<string, string> = {
  T1: 'T1 – Windows (LMD-2023)',
  T2: 'T2 – Linux (BETH)',
  T3: 'T3 – Cấy tấn công',
  LIVE: 'LIVE – Trực tiếp',
  ALL: 'Tất cả',
};

export const CONFIDENCE_LABEL: Record<string, string> = {
  HIGH: 'Cao',
  MEDIUM: 'Trung bình',
  LOW: 'Thấp',
  UNKNOWN: 'Không rõ',
};

export const METRIC_LABEL: Record<string, string> = {
  precision: 'Precision',
  recall: 'Recall',
  f1: 'F1',
  fpr: 'FPR',
  specificity: 'Specificity',
  auc_roc: 'AUC-ROC',
  auc_pr: 'AUC-PR',
  precision_at_100: 'P@100',
  train_seconds: 'Train (s)',
  infer_ms_per_1000: 'Suy luận (ms/1.000)',
};

/** Metric mà giá trị nhỏ hơn là tốt hơn (dùng để tô đậm giá trị tốt nhất) */
export const LOWER_IS_BETTER = new Set(['fpr', 'train_seconds', 'infer_ms_per_1000']);

export const NA_REASON_LABEL: Record<string, string> = {
  NO_POSITIVE_IN_TRAIN: 'Không có mẫu dương trong tập huấn luyện',
  NO_POSITIVE: 'Không có mẫu dương',
  NO_NEGATIVE: 'Không có mẫu âm',
  ZERO_DENOMINATOR: 'Mẫu số bằng 0',
  SINGLE_CLASS: 'Chỉ có một lớp',
  TEST_TOO_SMALL: 'Tập test < 100 sự kiện',
  NOT_TRAINED: 'Mô hình không huấn luyện được',
  NOT_APPLICABLE: 'Không áp dụng cho mô hình/kịch bản này',
  ONLY_T3: 'Chỉ có ở kịch bản T3',
  TIMEOUT: 'Hết thời gian chờ',
  UNSCORED: 'Chưa chấm điểm',
  NO_LABEL: 'Kịch bản không có nhãn (LIVE/UPLOAD)',
  NO_EXPLAINER: 'Track không có mô hình giải thích',
  NO_DATA: 'Chưa có dữ liệu',
};

export function naReasonText(reason: string | null | undefined): string {
  if (!reason) return 'Không tính được';
  const key = reason.replace(/^N\/A:/, '');
  return NA_REASON_LABEL[key] ?? key;
}
