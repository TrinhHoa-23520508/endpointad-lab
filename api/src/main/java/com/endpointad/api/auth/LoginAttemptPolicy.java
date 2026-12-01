package com.endpointad.api.auth;

import java.time.Duration;
import java.time.Instant;

/** Sai 5 lần trong 10 phút → khóa 5 phút (FR-AUT-001). Hàm thuần, thời gian truyền vào. */
public final class LoginAttemptPolicy {

    public static final int MAX_FAILURES = 5;
    public static final Duration FAILURE_WINDOW = Duration.ofMinutes(10);
    public static final Duration LOCK_DURATION = Duration.ofMinutes(5);

    /** Trạng thái đếm sai của một tài khoản. */
    public record AttemptState(int failedAttempts, Instant firstFailedAt, Instant lockedUntil) {

        public static final AttemptState CLEAN = new AttemptState(0, null, null);

        public boolean isLockedAt(Instant now) {
            return lockedUntil != null && now.isBefore(lockedUntil);
        }
    }

    private LoginAttemptPolicy() {
    }

    public static AttemptState afterFailure(AttemptState state, Instant now) {
        boolean windowExpired = state.firstFailedAt() == null
                || Duration.between(state.firstFailedAt(), now).compareTo(FAILURE_WINDOW) > 0;
        int failures = windowExpired ? 1 : state.failedAttempts() + 1;
        Instant firstFailedAt = windowExpired ? now : state.firstFailedAt();
        if (failures >= MAX_FAILURES) {
            return new AttemptState(0, null, now.plus(LOCK_DURATION));
        }
        return new AttemptState(failures, firstFailedAt, null);
    }

    public static long retryAfterSeconds(AttemptState state, Instant now) {
        return Math.max(1, Duration.between(now, state.lockedUntil()).toSeconds());
    }
}
