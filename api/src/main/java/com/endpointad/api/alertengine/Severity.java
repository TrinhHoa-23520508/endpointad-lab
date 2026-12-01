package com.endpointad.api.alertengine;

/** Mức độ cảnh báo (FR-ING-005), thứ tự tăng dần. */
public enum Severity {
    LOW, MEDIUM, HIGH, CRITICAL;

    public Severity atLeast(Severity floor) {
        return compareTo(floor) >= 0 ? this : floor;
    }
}
