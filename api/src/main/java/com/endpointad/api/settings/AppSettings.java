package com.endpointad.api.settings;

import com.endpointad.api.alertengine.SeverityBoundaries;
import java.time.Duration;
import java.time.Instant;

/** Cài đặt mức độ + khoảng gom (FR-SET-001), một dòng app_setting. */
public record AppSettings(double b1, double b2, double b3, int groupingWindowSeconds, Instant updatedAt,
                          String updatedBy) {

    public SeverityBoundaries boundaries() {
        return new SeverityBoundaries(b1, b2, b3);
    }

    public Duration groupingWindow() {
        return Duration.ofSeconds(groupingWindowSeconds);
    }
}
