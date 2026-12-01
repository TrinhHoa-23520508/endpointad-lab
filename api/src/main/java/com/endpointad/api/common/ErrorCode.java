package com.endpointad.api.common;

import org.springframework.http.HttpStatus;

/** Mã lỗi SRS 3.18 – nguồn duy nhất cho mã và HTTP status. */
public enum ErrorCode {
    AUTH_INVALID_CREDENTIALS(HttpStatus.UNAUTHORIZED, "Tên đăng nhập hoặc mật khẩu không đúng"),
    AUTH_LOCKED(HttpStatus.LOCKED, "Tài khoản tạm khóa, thử lại sau"),
    AUTH_TOKEN_EXPIRED(HttpStatus.UNAUTHORIZED, "Phiên đăng nhập đã hết hạn"),
    ACCESS_DENIED(HttpStatus.FORBIDDEN, "Không có quyền thực hiện thao tác"),
    NOT_FOUND(HttpStatus.NOT_FOUND, "Không tìm thấy"),
    INPUT_INVALID(HttpStatus.BAD_REQUEST, "Dữ liệu đầu vào không hợp lệ"),
    PAYLOAD_TOO_LARGE(HttpStatus.PAYLOAD_TOO_LARGE, "Lô dữ liệu quá lớn"),
    IMPORT_DUPLICATE(HttpStatus.CONFLICT, "Artifact đã được nạp"),
    IMPORT_VERSION_MISMATCH(HttpStatus.UNPROCESSABLE_ENTITY, "Phiên bản hợp đồng artifact không hỗ trợ"),
    ARTIFACT_INCOMPLETE(HttpStatus.UNPROCESSABLE_ENTITY, "Artifact thiếu tệp bắt buộc"),
    MODEL_NOT_AVAILABLE(HttpStatus.UNPROCESSABLE_ENTITY, "Không có mô hình cho track này"),
    ML_SERVICE_UNAVAILABLE(HttpStatus.SERVICE_UNAVAILABLE, "Dịch vụ ML không khả dụng"),
    LLM_UNAVAILABLE(HttpStatus.SERVICE_UNAVAILABLE, "Dịch vụ diễn giải LLM không khả dụng"),
    LLM_QUOTA_EXCEEDED(HttpStatus.TOO_MANY_REQUESTS, "Vượt hạn mức diễn giải LLM"),
    LLM_OUTPUT_INVALID(HttpStatus.BAD_GATEWAY, "Đầu ra LLM không hợp lệ"),
    REPLAY_INVALID_STATE(HttpStatus.CONFLICT, "Lệnh không hợp lệ với trạng thái phiên phát lại"),
    REPLAY_INJECT_UNSUPPORTED(HttpStatus.UNPROCESSABLE_ENTITY, "Chỉ chèn tấn công vào phiên track W"),
    REPLAY_SOURCE_FORBIDDEN(HttpStatus.FORBIDDEN, "Chỉ được phát lại split test"),
    ALERT_INVALID_STATE(HttpStatus.CONFLICT, "Chuyển trạng thái cảnh báo không hợp lệ"),
    EXPORT_TOO_LARGE(HttpStatus.PAYLOAD_TOO_LARGE, "Kết quả xuất vượt 100.000 dòng"),
    UPLOAD_TOO_LARGE(HttpStatus.PAYLOAD_TOO_LARGE, "Tệp vượt 50 MiB hoặc 200.000 dòng"),
    UPLOAD_SCHEMA_INVALID(HttpStatus.UNPROCESSABLE_ENTITY, "Tệp thiếu cột bắt buộc hoặc sai mã hóa"),
    JOB_INVALID_STATE(HttpStatus.CONFLICT, "Thao tác không hợp lệ với trạng thái job"),
    INTERNAL_ERROR(HttpStatus.INTERNAL_SERVER_ERROR, "Lỗi hệ thống");

    private final HttpStatus status;
    private final String defaultMessage;

    ErrorCode(HttpStatus status, String defaultMessage) {
        this.status = status;
        this.defaultMessage = defaultMessage;
    }

    public HttpStatus status() {
        return status;
    }

    public String defaultMessage() {
        return defaultMessage;
    }
}
