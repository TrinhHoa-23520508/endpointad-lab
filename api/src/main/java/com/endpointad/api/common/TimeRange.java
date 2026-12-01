package com.endpointad.api.common;

import java.time.Duration;
import java.time.Instant;
import java.time.format.DateTimeParseException;

/** Khoảng thời gian lọc [from, to) tùy chọn; from < to, ≤ 90 ngày (FLT, Bảng 7). */
public record TimeRange(Instant from, Instant to) {

    public static final Duration MAX_RANGE = Duration.ofDays(90);
    public static final TimeRange ALL = new TimeRange(null, null);

    public static TimeRange parse(String from, String to) {
        TimeRange range = new TimeRange(instant("from", from), instant("to", to));
        if (range.from != null && range.to != null) {
            if (!range.from.isBefore(range.to)) {
                throw ApiException.invalid("from", "must be before to");
            }
            if (Duration.between(range.from, range.to).compareTo(MAX_RANGE) > 0) {
                throw ApiException.invalid("to", "range must be <= 90 days");
            }
        }
        return range;
    }

    private static Instant instant(String field, String value) {
        if (value == null || value.isBlank()) {
            return null;
        }
        try {
            return Instant.parse(value);
        } catch (DateTimeParseException e) {
            throw ApiException.invalid(field, "ISO 8601 UTC expected");
        }
    }
}
