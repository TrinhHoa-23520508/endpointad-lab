package com.endpointad.api.scoring;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.HexFormat;
import java.util.UUID;

/** Quy tắc event_uid cho LIVE / UPLOAD / sự kiện chèn (API_CONTRACT §0). */
public final class EventUids {

    private static final DateTimeFormatter ISO_MS =
            DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm:ss.SSS'Z'").withZone(ZoneOffset.UTC);

    private EventUids() {
    }

    public static String live(EndpointEvent e) {
        return sha256("live|" + e.hostId() + "|" + ISO_MS.format(e.ts()) + "|" + e.eventCode() + "|"
                + nullToEmpty(e.processName()) + "|" + nullToEmpty(e.commandLine()));
    }

    public static String upload(UUID jobId, long rowNumber) {
        return sha256("upload|" + jobId + "|" + rowNumber);
    }

    public static String injected(UUID sessionId, String attackScenarioId, int injectSeq, int index) {
        return sha256("inject|" + sessionId + "|" + attackScenarioId + "|" + injectSeq + "|" + index);
    }

    public static String isoMillis(Instant ts) {
        return ISO_MS.format(ts);
    }

    static String sha256(String input) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            return HexFormat.of().formatHex(digest.digest(input.getBytes(StandardCharsets.UTF_8)));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    private static String nullToEmpty(String value) {
        return value == null ? "" : value;
    }
}
