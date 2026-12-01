package com.endpointad.api.scoring;

/** Lỗi gọi ML Service: code là mã lỗi ML (MODEL_NOT_AVAILABLE, LLM_*) hoặc ML_SERVICE_UNAVAILABLE khi timeout/mạng. */
public class MlServiceException extends RuntimeException {

    public static final String UNAVAILABLE = "ML_SERVICE_UNAVAILABLE";

    private final String code;
    private final int httpStatus;
    private final Integer retryAfterSeconds;

    public MlServiceException(String code, int httpStatus, Integer retryAfterSeconds, String message) {
        super(message);
        this.code = code;
        this.httpStatus = httpStatus;
        this.retryAfterSeconds = retryAfterSeconds;
    }

    public static MlServiceException unavailable(String message) {
        return new MlServiceException(UNAVAILABLE, 503, null, message);
    }

    public String code() {
        return code;
    }

    public int httpStatus() {
        return httpStatus;
    }

    public Integer retryAfterSeconds() {
        return retryAfterSeconds;
    }
}
