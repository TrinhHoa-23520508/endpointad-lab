package com.endpointad.api.alertengine;

/** Biên mức độ b1 < b2 < b3 trên margin m (FR-SET-001). */
public record SeverityBoundaries(double b1, double b2, double b3) {

    public static final SeverityBoundaries DEFAULT = new SeverityBoundaries(0.25, 0.5, 0.75);

    public SeverityBoundaries {
        if (!(0 < b1 && b1 < b2 && b2 < b3 && b3 < 1)) {
            throw new IllegalArgumentException("Biên mức độ phải thỏa 0 < b1 < b2 < b3 < 1");
        }
    }
}
