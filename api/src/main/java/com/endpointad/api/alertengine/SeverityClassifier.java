package com.endpointad.api.alertengine;

import com.endpointad.api.alert.AlertSummary;
import java.util.Collection;
import java.util.Set;

/** Phân mức độ theo margin m = (s − τens)/(1 − τens) và luật nâng mức theo technique (FR-ING-005). */
public final class SeverityClassifier {

    static final Set<String> ESCALATING_TACTICS = Set.of("Credential Access", "Lateral Movement");
    private static final String HIGH_CONFIDENCE = "HIGH";

    private SeverityClassifier() {
    }

    public static double margin(double ensembleScore, double tauEns) {
        if (tauEns >= 1.0) {
            return 1.0;
        }
        return (ensembleScore - tauEns) / (1.0 - tauEns);
    }

    public static Severity classify(double ensembleScore, double tauEns, SeverityBoundaries boundaries) {
        double margin = margin(ensembleScore, tauEns);
        if (margin < boundaries.b1()) {
            return Severity.LOW;
        }
        if (margin < boundaries.b2()) {
            return Severity.MEDIUM;
        }
        if (margin < boundaries.b3()) {
            return Severity.HIGH;
        }
        return Severity.CRITICAL;
    }

    public static Severity applyTechniqueBump(Severity severity, Collection<AlertSummary.Technique> techniques) {
        boolean escalate = techniques.stream().anyMatch(t -> HIGH_CONFIDENCE.equals(t.confidence())
                && ESCALATING_TACTICS.contains(t.tactic()));
        return escalate ? severity.atLeast(Severity.HIGH) : severity;
    }

    public static Severity classifyAlert(double maxScore, double tauEns, SeverityBoundaries boundaries,
                                         Collection<AlertSummary.Technique> techniques) {
        return applyTechniqueBump(classify(maxScore, tauEns, boundaries), techniques);
    }
}
