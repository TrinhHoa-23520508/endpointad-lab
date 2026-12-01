package com.endpointad.api.ingest;

import com.endpointad.api.common.ApiException.FieldError;
import com.endpointad.api.scoring.EndpointEvent;
import java.time.Duration;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;

/**
 * Kiểm một sự kiện thô endpoint_event (DR-01, quy tắc ING/UPL của Bảng 7) — dùng chung cho ingest JSON và CSV upload.
 * Hàm thuần: thời điểm hiện tại truyền vào.
 */
public final class RawEventParser {

    public static final Duration MAX_FUTURE = Duration.ofHours(24);
    public static final List<String> REQUIRED = List.of("ts", "host_id", "os_family", "log_channel", "event_code");
    public static final Set<String> KNOWN = Set.of("event_uid", "ts", "host_id", "os_family", "log_channel",
            "event_category", "event_code", "user", "process_name", "parent_process_name", "command_line", "target",
            "outcome", "num_args", "raw_message", "label");
    private static final Map<String, String> OS_BY_TRACK = Map.of("W", "windows", "L", "linux");
    private static final Pattern UID = Pattern.compile("[0-9a-f]{64}");
    private static final Pattern EPOCH_MS = Pattern.compile("-?\\d{1,15}");
    private static final int MAX_TEXT = 32_768;
    private static final int MAX_RAW_MESSAGE = 2_000;
    private static final int MAX_NUM_ARGS = 100_000;

    public record Parsed(EndpointEvent event, List<FieldError> errors) {

        public boolean valid() {
            return errors.isEmpty();
        }
    }

    private RawEventParser() {
    }

    public static String osFamilyOf(String track) {
        return OS_BY_TRACK.get(track);
    }

    public static String trackOf(String osFamily) {
        return "linux".equals(osFamily) ? "L" : "windows".equals(osFamily) ? "W" : null;
    }

    /** @param track W|L; null = không kiểm khớp os_family (upload tự nhận track) */
    public static Parsed parse(Map<String, String> raw, String track, Instant now) {
        List<FieldError> errors = new ArrayList<>();
        Instant ts = parseTs(blankToNull(raw.get("ts")), now, errors);
        String host = text(raw, "host_id", 32, true, errors);
        String os = text(raw, "os_family", 16, true, errors);
        if (os != null && !OS_BY_TRACK.containsValue(os)) {
            errors.add(new FieldError("os_family", "must be windows|linux"));
        } else if (os != null && track != null && !os.equals(osFamilyOf(track))) {
            errors.add(new FieldError("os_family", "does not match track " + track));
        }
        String channel = text(raw, "log_channel", 16, true, errors);
        String code = text(raw, "event_code", 32, true, errors);
        String uid = blankToNull(raw.get("event_uid"));
        if (uid != null && !UID.matcher(uid).matches()) {
            errors.add(new FieldError("event_uid", "must be 64 lowercase hex"));
        }
        EndpointEvent event = new EndpointEvent(uid, ts, host, os, channel,
                text(raw, "event_category", 16, false, errors), code, text(raw, "user", 64, false, errors),
                text(raw, "process_name", 256, false, errors), text(raw, "parent_process_name", 256, false, errors),
                text(raw, "command_line", MAX_TEXT, false, errors), text(raw, "target", MAX_TEXT, false, errors),
                text(raw, "outcome", 32, false, errors), integer(raw, "num_args", 0, MAX_NUM_ARGS, errors),
                truncate(blankToNull(raw.get("raw_message")), MAX_RAW_MESSAGE), integer(raw, "label", 0, 1, errors),
                null, null, null, null, track, null, null, null);
        return new Parsed(event, errors);
    }

    private static Instant parseTs(String value, Instant now, List<FieldError> errors) {
        if (value == null) {
            errors.add(new FieldError("ts", "missing"));
            return null;
        }
        Instant ts;
        try {
            ts = EPOCH_MS.matcher(value).matches()
                    ? Instant.ofEpochMilli(Long.parseLong(value))
                    : OffsetDateTime.parse(value).toInstant();
        } catch (DateTimeParseException | NumberFormatException e) {
            errors.add(new FieldError("ts", "must be ISO 8601 with offset or epoch ms"));
            return null;
        }
        if (ts.isAfter(now.plus(MAX_FUTURE))) {
            errors.add(new FieldError("ts", "more than 24h in the future"));
        }
        return ts;
    }

    private static String text(Map<String, String> raw, String field, int maxLength, boolean required,
                               List<FieldError> errors) {
        String value = blankToNull(raw.get(field));
        if (value == null) {
            if (required) {
                errors.add(new FieldError(field, "missing"));
            }
            return null;
        }
        if (value.length() > maxLength) {
            errors.add(new FieldError(field, "longer than " + maxLength));
        }
        return value;
    }

    private static Integer integer(Map<String, String> raw, String field, int min, int max, List<FieldError> errors) {
        String value = blankToNull(raw.get(field));
        if (value == null) {
            return null;
        }
        try {
            int parsed = (int) Double.parseDouble(value);
            if (parsed < min || parsed > max || parsed != Double.parseDouble(value)) {
                errors.add(new FieldError(field, "must be an integer in " + min + ".." + max));
                return null;
            }
            return parsed;
        } catch (NumberFormatException e) {
            errors.add(new FieldError(field, "must be an integer"));
            return null;
        }
    }

    private static String blankToNull(String value) {
        return value == null || value.isBlank() ? null : value.trim();
    }

    private static String truncate(String value, int max) {
        return value == null || value.length() <= max ? value : value.substring(0, max);
    }
}
