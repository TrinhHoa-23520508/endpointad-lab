package com.endpointad.api.common;

import java.util.List;

/** Ngoại lệ nghiệp vụ duy nhất; ProblemDetailsAdvice ánh xạ sang JSON lỗi chung. */
public class ApiException extends RuntimeException {

    public record FieldError(String field, String reason) {}

    private final ErrorCode code;
    private final List<FieldError> details;
    private final Integer retryAfterSeconds;

    public ApiException(ErrorCode code) {
        this(code, code.defaultMessage(), List.of(), null);
    }

    public ApiException(ErrorCode code, String message) {
        this(code, message, List.of(), null);
    }

    public ApiException(ErrorCode code, String message, List<FieldError> details) {
        this(code, message, details, null);
    }

    public ApiException(ErrorCode code, String message, List<FieldError> details, Integer retryAfterSeconds) {
        super(message);
        this.code = code;
        this.details = details == null ? List.of() : List.copyOf(details);
        this.retryAfterSeconds = retryAfterSeconds;
    }

    public static ApiException notFound(String what) {
        return new ApiException(ErrorCode.NOT_FOUND, "Không tìm thấy " + what);
    }

    public static ApiException invalid(String field, String reason) {
        return new ApiException(ErrorCode.INPUT_INVALID, ErrorCode.INPUT_INVALID.defaultMessage(),
                List.of(new FieldError(field, reason)));
    }

    public ErrorCode code() {
        return code;
    }

    public List<FieldError> details() {
        return details;
    }

    public Integer retryAfterSeconds() {
        return retryAfterSeconds;
    }
}
