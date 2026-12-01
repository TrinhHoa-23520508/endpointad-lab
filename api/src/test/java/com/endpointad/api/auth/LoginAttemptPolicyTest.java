package com.endpointad.api.auth;

import static org.assertj.core.api.Assertions.assertThat;

import com.endpointad.api.auth.LoginAttemptPolicy.AttemptState;
import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class LoginAttemptPolicyTest {

    private static final Instant T0 = Instant.parse("2026-11-30T08:00:00Z");

    @Test
    void fifthFailureWithinTenMinutesLocksForFiveMinutes() {
        AttemptState state = AttemptState.CLEAN;
        for (int i = 0; i < 4; i++) {
            state = LoginAttemptPolicy.afterFailure(state, T0.plusSeconds(60L * i));
            assertThat(state.isLockedAt(T0.plusSeconds(60L * i))).isFalse();
        }
        Instant fifth = T0.plusSeconds(240);
        state = LoginAttemptPolicy.afterFailure(state, fifth);
        assertThat(state.isLockedAt(fifth)).isTrue();
        assertThat(state.lockedUntil()).isEqualTo(fifth.plus(Duration.ofMinutes(5)));
        assertThat(state.isLockedAt(fifth.plus(Duration.ofMinutes(5)))).isFalse();
        assertThat(LoginAttemptPolicy.retryAfterSeconds(state, fifth)).isEqualTo(300);
    }

    @Test
    void failuresOutsideWindowRestartCount() {
        AttemptState state = AttemptState.CLEAN;
        for (int i = 0; i < 4; i++) {
            state = LoginAttemptPolicy.afterFailure(state, T0.plusSeconds(i));
        }
        state = LoginAttemptPolicy.afterFailure(state, T0.plus(Duration.ofMinutes(11)));
        assertThat(state.failedAttempts()).isEqualTo(1);
        assertThat(state.lockedUntil()).isNull();
    }
}
