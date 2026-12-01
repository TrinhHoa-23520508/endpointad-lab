package com.endpointad.api.alert;

import java.util.Map;
import java.util.Set;

/** Trạng thái cảnh báo và máy trạng thái SRS 3.16 (§6.1). */
public enum AlertStatus {
    NEW, ACKNOWLEDGED, RESOLVED, FALSE_POSITIVE;

    private static final Map<AlertStatus, Set<AlertStatus>> TRANSITIONS = Map.of(
            NEW, Set.of(ACKNOWLEDGED, RESOLVED, FALSE_POSITIVE),
            ACKNOWLEDGED, Set.of(RESOLVED, FALSE_POSITIVE),
            RESOLVED, Set.of(),
            FALSE_POSITIVE, Set.of());

    public boolean canTransitionTo(AlertStatus target) {
        return TRANSITIONS.get(this).contains(target);
    }

    public boolean isOpen() {
        return this == NEW || this == ACKNOWLEDGED;
    }

    public boolean requiresNote() {
        return this == FALSE_POSITIVE;
    }
}
