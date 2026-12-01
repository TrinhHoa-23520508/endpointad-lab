package com.endpointad.api.common;

import com.fasterxml.jackson.annotation.JsonInclude;
import java.util.List;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.MissingServletRequestParameterException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.method.annotation.HandlerMethodValidationException;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;
import org.springframework.web.multipart.MaxUploadSizeExceededException;

/** Ánh xạ mọi lỗi sang Problem Details {code,status,message,details,traceId} (SRS 3.18). */
@RestControllerAdvice
public class ProblemDetailsAdvice {

    private static final Logger log = LoggerFactory.getLogger(ProblemDetailsAdvice.class);

    @JsonInclude(JsonInclude.Include.NON_NULL)
    public record Problem(String code, int status, String message, List<ApiException.FieldError> details, String traceId) {}

    public static Problem problemOf(ErrorCode code, String message, List<ApiException.FieldError> details) {
        return new Problem(code.name(), code.status().value(), message, details, MDC.get(TraceIdFilter.MDC_KEY));
    }

    @ExceptionHandler(ApiException.class)
    public ResponseEntity<Problem> handleApi(ApiException ex) {
        ResponseEntity.BodyBuilder builder = ResponseEntity.status(ex.code().status())
                .contentType(MediaType.APPLICATION_PROBLEM_JSON);
        if (ex.retryAfterSeconds() != null) {
            builder.header(HttpHeaders.RETRY_AFTER, String.valueOf(ex.retryAfterSeconds()));
        }
        return builder.body(problemOf(ex.code(), ex.getMessage(), ex.details()));
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<Problem> handleValidation(MethodArgumentNotValidException ex) {
        List<ApiException.FieldError> details = ex.getBindingResult().getFieldErrors().stream()
                .map(e -> new ApiException.FieldError(e.getField(), e.getDefaultMessage()))
                .toList();
        return handleApi(new ApiException(ErrorCode.INPUT_INVALID, ErrorCode.INPUT_INVALID.defaultMessage(), details));
    }

    @ExceptionHandler({HandlerMethodValidationException.class, MissingServletRequestParameterException.class,
            MethodArgumentTypeMismatchException.class, HttpMessageNotReadableException.class})
    public ResponseEntity<Problem> handleBadRequest(Exception ex) {
        return handleApi(new ApiException(ErrorCode.INPUT_INVALID, ErrorCode.INPUT_INVALID.defaultMessage(),
                List.of(new ApiException.FieldError("request", ex.getClass().getSimpleName()))));
    }

    @ExceptionHandler(MaxUploadSizeExceededException.class)
    public ResponseEntity<Problem> handleUploadSize(MaxUploadSizeExceededException ex) {
        return handleApi(new ApiException(ErrorCode.UPLOAD_TOO_LARGE));
    }

    @ExceptionHandler(AccessDeniedException.class)
    public ResponseEntity<Problem> handleDenied(AccessDeniedException ex) {
        return handleApi(new ApiException(ErrorCode.ACCESS_DENIED));
    }

    @ExceptionHandler(Exception.class)
    public ResponseEntity<Problem> handleUnexpected(Exception ex) {
        log.error("Unhandled error", ex);
        return handleApi(new ApiException(ErrorCode.INTERNAL_ERROR));
    }
}
