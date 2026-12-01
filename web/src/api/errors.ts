import type { Problem, ProblemDetail } from './types';

export class ApiError extends Error {
  readonly code: string;
  readonly status: number;
  readonly details: ProblemDetail[];
  readonly traceId?: string;
  readonly retryAfterSeconds?: number;

  constructor(problem: Problem, retryAfterSeconds?: number) {
    super(problem.message || problem.code);
    this.name = 'ApiError';
    this.code = problem.code;
    this.status = problem.status;
    this.details = problem.details ?? [];
    this.traceId = problem.traceId;
    this.retryAfterSeconds = retryAfterSeconds;
  }
}

const MESSAGES: Record<string, string> = {
  AUTH_INVALID_CREDENTIALS: 'Tên đăng nhập hoặc mật khẩu không đúng.',
  AUTH_LOCKED: 'Tài khoản tạm khóa do đăng nhập sai nhiều lần. Thử lại sau 5 phút hoặc liên hệ quản trị.',
  AUTH_TOKEN_EXPIRED: 'Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.',
  ACCESS_DENIED: 'Bạn không có quyền thực hiện thao tác này.',
  NOT_FOUND: 'Không tìm thấy dữ liệu yêu cầu.',
  INPUT_INVALID: 'Tham số không hợp lệ. Bộ lọc/dữ liệu cũ được giữ nguyên.',
  IMPORT_DUPLICATE: 'Artifact này đã được nạp (trùng SHA-256). Có thể kích hoạt lại bản đã nạp.',
  IMPORT_VERSION_MISMATCH: 'Phiên bản hợp đồng artifact không phải 1.0. Cần xuất lại artifact.',
  MODEL_NOT_AVAILABLE: 'Track này chưa có mô hình. Hãy nạp artifact phù hợp.',
  ML_SERVICE_UNAVAILABLE: 'Dịch vụ ML không phản hồi – hệ thống dùng điểm tính sẵn.',
  LLM_UNAVAILABLE: 'Dịch vụ LLM tạm thời không khả dụng. SHAP vẫn hiển thị; bạn có thể thử lại.',
  LLM_QUOTA_EXCEEDED: 'Vượt hạn mức gọi LLM. Vui lòng chờ rồi thử lại.',
  LLM_OUTPUT_INVALID: 'LLM trả kết quả sai định dạng, không được lưu. Hãy thử lại.',
  REPLAY_INVALID_STATE: 'Lệnh không hợp lệ ở trạng thái hiện tại của phiên (hoặc vượt số phiên cho phép).',
  REPLAY_INJECT_UNSUPPORTED: 'Không thể chèn tấn công vào phiên track Linux (T2). Dùng phiên T1/T3.',
  REPLAY_SOURCE_FORBIDDEN: 'Chỉ được phát lại dữ liệu tập test của artifact đang hoạt động.',
  ALERT_INVALID_STATE: 'Không thể chuyển trạng thái cảnh báo này (đã đóng hoặc chuyển không hợp lệ).',
  EXPORT_TOO_LARGE: 'Kết quả vượt 100.000 dòng. Hãy thu hẹp bộ lọc rồi xuất lại.',
  UPLOAD_TOO_LARGE: 'Tệp vượt 50 MiB hoặc 200.000 dòng. Hãy chia nhỏ tệp.',
  UPLOAD_SCHEMA_INVALID: 'Tệp CSV thiếu cột bắt buộc hoặc sai mã hóa (cần UTF-8, dấu phẩy).',
  JOB_INVALID_STATE: 'Không thể thao tác job ở trạng thái hiện tại (chờ job kết thúc).',
  PAYLOAD_TOO_LARGE: 'Dữ liệu gửi lên vượt giới hạn kích thước.',
  NETWORK_ERROR: 'Không kết nối được máy chủ. Kiểm tra mạng hoặc dịch vụ API.',
  INTERNAL_ERROR: 'Lỗi máy chủ. Vui lòng thử lại sau.',
};

export function errorMessage(code: string, fallback?: string): string {
  return MESSAGES[code] ?? fallback ?? 'Đã xảy ra lỗi không xác định.';
}

/** Thông điệp tiếng Việt cho mọi lỗi (ApiError hoặc lỗi JS) */
export function describeError(err: unknown): string {
  if (err instanceof ApiError) {
    const base = errorMessage(err.code, err.message);
    if (err.code === 'LLM_QUOTA_EXCEEDED' && err.retryAfterSeconds) {
      return `${base} (thử lại sau ${err.retryAfterSeconds} giây)`;
    }
    if (err.code === 'INPUT_INVALID' && err.details.length > 0) {
      return `${base} ${err.details.map((d) => `${d.field}: ${d.reason}`).join('; ')}`;
    }
    return base;
  }
  if (err instanceof Error) return err.message;
  return errorMessage('UNKNOWN');
}

export function parseRetryAfter(header: string | null): number | undefined {
  if (!header) return undefined;
  const seconds = Number(header);
  if (Number.isFinite(seconds)) return Math.max(0, Math.round(seconds));
  const date = Date.parse(header);
  if (Number.isNaN(date)) return undefined;
  return Math.max(0, Math.round((date - Date.now()) / 1000));
}

/** Chuẩn hóa thân lỗi bất kỳ về Problem */
export function toProblem(status: number, body: unknown): Problem {
  if (body && typeof body === 'object' && 'code' in body) {
    const b = body as Partial<Problem>;
    return {
      code: String(b.code),
      status: b.status ?? status,
      message: b.message ?? '',
      details: b.details ?? [],
      traceId: b.traceId,
    };
  }
  const code = status === 401 ? 'AUTH_TOKEN_EXPIRED' : status === 403 ? 'ACCESS_DENIED' : status === 404 ? 'NOT_FOUND' : 'INTERNAL_ERROR';
  return { code, status, message: '', details: [] };
}
