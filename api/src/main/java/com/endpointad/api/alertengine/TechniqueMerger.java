package com.endpointad.api.alertengine;

import com.endpointad.api.alert.AlertSummary;
import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** Gộp technique của các sự kiện trong cảnh báo: mỗi technique một lần, giữ mức tin cậy cao nhất. */
public final class TechniqueMerger {

    private static final List<String> CONFIDENCE_ORDER = List.of("LOW", "MEDIUM", "HIGH");

    private TechniqueMerger() {
    }

    public static List<AlertSummary.Technique> merge(Collection<AlertSummary.Technique> techniques) {
        Map<String, AlertSummary.Technique> best = new LinkedHashMap<>();
        for (AlertSummary.Technique t : techniques) {
            best.merge(t.techniqueId(), t, (a, b) -> rank(b) > rank(a) ? b : a);
        }
        return new ArrayList<>(best.values());
    }

    public static int rank(AlertSummary.Technique technique) {
        return CONFIDENCE_ORDER.indexOf(technique.confidence());
    }
}
