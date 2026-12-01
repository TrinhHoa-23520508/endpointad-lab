package com.endpointad.api.analytics;

import com.endpointad.api.common.ApiException;
import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.Map;

/** Chọn bucket timeline 1m/5m/1h/1d, tự tăng để ≤ 500 điểm (FR-OVR-002). */
public record TimelineBucket(String label, long seconds) {

    public static final int MAX_POINTS = 500;
    private static final Map<String, Long> STANDARD = new LinkedHashMap<>();

    static {
        STANDARD.put("1m", 60L);
        STANDARD.put("5m", 300L);
        STANDARD.put("1h", 3_600L);
        STANDARD.put("1d", 86_400L);
    }

    public static TimelineBucket choose(String requested, Duration range) {
        String req = requested == null || requested.isBlank() ? "auto" : requested;
        if (!req.equals("auto") && !STANDARD.containsKey(req)) {
            throw ApiException.invalid("bucket", "auto|1m|5m|1h|1d");
        }
        long minSeconds = req.equals("auto") ? 0 : STANDARD.get(req);
        long rangeSeconds = Math.max(1, range.toSeconds());
        for (Map.Entry<String, Long> e : STANDARD.entrySet()) {
            if (e.getValue() >= minSeconds && rangeSeconds / e.getValue() < MAX_POINTS) {
                return new TimelineBucket(e.getKey(), e.getValue());
            }
        }
        long days = (rangeSeconds / 86_400L) / (MAX_POINTS - 1) + 1;
        return new TimelineBucket(days + "d", days * 86_400L);
    }
}
