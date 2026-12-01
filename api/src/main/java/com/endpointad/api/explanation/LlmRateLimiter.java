package com.endpointad.api.explanation;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Map;
import java.util.OptionalLong;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Component;

/** ≤ 10 lần gọi LLM mới/phút/người (FR-XAI-003), cửa sổ trượt 60 giây trong bộ nhớ. */
@Component
public class LlmRateLimiter {

    public static final int MAX_CALLS_PER_WINDOW = 10;
    public static final Duration WINDOW = Duration.ofMinutes(1);

    private final Clock clock;
    private final Map<String, Deque<Instant>> calls = new ConcurrentHashMap<>();

    public LlmRateLimiter(Clock clock) {
        this.clock = clock;
    }

    /** Ghi nhận một lần gọi nếu còn hạn mức; ngược lại trả số giây phải chờ (Retry-After). */
    public OptionalLong tryAcquire(String username) {
        Instant now = clock.instant();
        Deque<Instant> history = calls.computeIfAbsent(username, k -> new ArrayDeque<>());
        synchronized (history) {
            while (!history.isEmpty() && !history.peekFirst().isAfter(now.minus(WINDOW))) {
                history.pollFirst();
            }
            if (history.size() >= MAX_CALLS_PER_WINDOW) {
                long wait = Duration.between(now, history.peekFirst().plus(WINDOW)).toSeconds();
                return OptionalLong.of(Math.max(1, wait + 1));
            }
            history.addLast(now);
            return OptionalLong.empty();
        }
    }
}
