package com.endpointad.api.common;

import java.util.Map;
import java.util.Optional;
import java.util.regex.Pattern;

/** Tham số scenario ∈ T1|T2|T3|LIVE|UPLOAD-&lt;jobId&gt;|ALL (mặc định T1). ALL = không lọc. */
public record Scenario(String value) {

    public static final String ALL = "ALL";
    public static final String DEFAULT = "T1";
    public static final Map<String, String> ARTIFACT_TRACKS = Map.of("T1", "W", "T2", "L", "T3", "W");
    private static final Pattern VALID = Pattern.compile("^(T1|T2|T3|LIVE|ALL|UPLOAD-[0-9a-fA-F-]{1,40})$");

    public static Scenario parse(String raw) {
        String value = raw == null || raw.isBlank() ? DEFAULT : raw.trim();
        if (!VALID.matcher(value).matches()) {
            throw ApiException.invalid("scenario", "T1|T2|T3|LIVE|UPLOAD-<jobId>|ALL");
        }
        return new Scenario(value);
    }

    public boolean isAll() {
        return ALL.equals(value);
    }

    public boolean isArtifactScenario() {
        return ARTIFACT_TRACKS.containsKey(value);
    }

    public Optional<String> artifactTrack() {
        return Optional.ofNullable(ARTIFACT_TRACKS.get(value));
    }
}
