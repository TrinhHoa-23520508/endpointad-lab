package com.endpointad.api.scoring;

import com.endpointad.api.alert.AlertSummary;

/** Tiện ích technique ATT&CK: link attack.mitre.org luôn có (FR-XAI-002). */
public final class Techniques {

    private static final String MITRE_BASE = "https://attack.mitre.org/techniques/";

    private Techniques() {
    }

    public static String url(String techniqueId) {
        return MITRE_BASE + techniqueId.replace('.', '/') + "/";
    }

    public static AlertSummary.Technique of(String techniqueId, String name, String tactic, String confidence,
                                            String source, String url) {
        return new AlertSummary.Technique(techniqueId, name, tactic, confidence, source,
                url != null ? url : url(techniqueId));
    }

    public static AlertSummary.Technique of(MlDtos.Candidate c) {
        return of(c.techniqueId(), c.name(), c.tactic(), c.confidence(), c.source(), null);
    }
}
