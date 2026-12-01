package com.endpointad.api.config;

import com.endpointad.api.common.ApiException;
import com.endpointad.api.common.ErrorCode;
import com.endpointad.api.common.ProblemDetailsAdvice;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

/** 403 từ @PreAuthorize: ghi audit rồi trả Problem JSON chung (FR-AUT-003). */
@RestControllerAdvice
@Order(Ordered.HIGHEST_PRECEDENCE)
public class AccessDeniedAuditAdvice {

    private final SecurityProblemHandlers handlers;
    private final ProblemDetailsAdvice problems;

    public AccessDeniedAuditAdvice(SecurityProblemHandlers handlers, ProblemDetailsAdvice problems) {
        this.handlers = handlers;
        this.problems = problems;
    }

    @ExceptionHandler(AccessDeniedException.class)
    public ResponseEntity<ProblemDetailsAdvice.Problem> handle(AccessDeniedException ex, HttpServletRequest request) {
        handlers.recordDenied(request);
        return problems.handleApi(new ApiException(ErrorCode.ACCESS_DENIED));
    }
}
