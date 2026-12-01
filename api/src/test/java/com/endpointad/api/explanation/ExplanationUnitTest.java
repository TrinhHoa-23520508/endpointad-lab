package com.endpointad.api.explanation;

import static org.assertj.core.api.Assertions.assertThat;

import com.endpointad.api.common.ErrorCode;
import com.endpointad.api.scoring.MlDtos;
import com.endpointad.api.scoring.MlServiceException;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import org.junit.jupiter.api.Test;

class ExplanationUnitTest {

    @Test
    void rateLimiterAllowsTenCallsPerMinutePerUser() {
        MutableClock clock = new MutableClock(Instant.parse("2026-11-29T00:00:00Z"));
        LlmRateLimiter limiter = new LlmRateLimiter(clock);
        for (int i = 0; i < 10; i++) {
            assertThat(limiter.tryAcquire("a")).isEmpty();
        }
        assertThat(limiter.tryAcquire("a")).isPresent();
        assertThat(limiter.tryAcquire("b")).isEmpty();
        clock.now = clock.now.plusSeconds(61);
        assertThat(limiter.tryAcquire("a")).isEmpty();
    }

    @Test
    void faithfulnessIsCitedIntersectTopShapOverCited() {
        List<MlDtos.ShapItem> shap = List.of(new MlDtos.ShapItem("f1", null, 1.0, 0.3),
                new MlDtos.ShapItem("f2", null, 1.0, 0.2));
        assertThat(ExplanationService.faithfulness(List.of("f1", "x"), shap)).isEqualTo(0.5);
        assertThat(ExplanationService.faithfulness(List.of(), shap)).isZero();
    }

    @Test
    void mlErrorsMapToLlmCodes() {
        assertThat(ExplanationService.mapMlError(new MlServiceException("LLM_QUOTA_EXCEEDED", 429, 30, "q")))
                .satisfies(e -> {
                    assertThat(e.code()).isEqualTo(ErrorCode.LLM_QUOTA_EXCEEDED);
                    assertThat(e.retryAfterSeconds()).isEqualTo(30);
                });
        assertThat(ExplanationService.mapMlError(new MlServiceException("LLM_OUTPUT_INVALID", 502, null, "x")).code())
                .isEqualTo(ErrorCode.LLM_OUTPUT_INVALID);
        assertThat(ExplanationService.mapMlError(MlServiceException.unavailable("timeout")).code())
                .isEqualTo(ErrorCode.LLM_UNAVAILABLE);
    }

    static final class MutableClock extends Clock {
        Instant now;

        MutableClock(Instant now) {
            this.now = now;
        }

        @Override
        public ZoneOffset getZone() {
            return ZoneOffset.UTC;
        }

        @Override
        public Clock withZone(java.time.ZoneId zone) {
            return this;
        }

        @Override
        public Instant instant() {
            return now;
        }
    }
}
