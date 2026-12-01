package com.endpointad.api.alertengine;

import com.endpointad.api.alert.AlertSummary;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

/**
 * Gom bất thường liên tiếp cùng host cách nhau ≤ khoảng gom thành một nhóm cảnh báo (FR-ING-005).
 * Hàm thuần: không truy cập DB, dùng chung cho nạp artifact (api-core) và luồng trực tiếp (api-realtime).
 */
public final class AlertGrouper {

    public record Anomaly(String eventUid, String hostId, Instant ts, double score, String topModel,
                          List<AlertSummary.Technique> techniques, boolean injected) {}

    public record Group(String hostId, Instant firstTs, Instant lastTs, List<Anomaly> members, Anomaly maxMember) {

        public boolean injected() {
            return members.stream().anyMatch(Anomaly::injected);
        }

        public List<AlertSummary.Technique> techniques() {
            return TechniqueMerger.merge(members.stream().flatMap(m -> m.techniques().stream()).toList());
        }
    }

    private static final Comparator<Anomaly> BY_HOST_THEN_TS =
            Comparator.comparing(Anomaly::hostId).thenComparing(Anomaly::ts).thenComparing(Anomaly::eventUid);

    private AlertGrouper() {
    }

    public static List<Group> group(List<Anomaly> anomalies, Duration window) {
        List<Anomaly> sorted = anomalies.stream().sorted(BY_HOST_THEN_TS).toList();
        List<Group> groups = new ArrayList<>();
        List<Anomaly> current = new ArrayList<>();
        for (Anomaly anomaly : sorted) {
            if (!current.isEmpty() && !continues(current.get(current.size() - 1), anomaly, window)) {
                groups.add(toGroup(current));
                current = new ArrayList<>();
            }
            current.add(anomaly);
        }
        if (!current.isEmpty()) {
            groups.add(toGroup(current));
        }
        return groups;
    }

    /** True nếu bất thường mới thuộc cảnh báo đang mở có lastTs này (dùng cho luồng trực tiếp). */
    public static boolean withinWindow(Instant lastTs, Instant next, Duration window) {
        return !next.isBefore(lastTs) && Duration.between(lastTs, next).compareTo(window) <= 0;
    }

    private static boolean continues(Anomaly previous, Anomaly next, Duration window) {
        return previous.hostId().equals(next.hostId()) && withinWindow(previous.ts(), next.ts(), window);
    }

    private static Group toGroup(List<Anomaly> members) {
        Anomaly max = members.stream().max(Comparator.comparingDouble(Anomaly::score)).orElseThrow();
        return new Group(members.get(0).hostId(), members.get(0).ts(), members.get(members.size() - 1).ts(),
                List.copyOf(members), max);
    }
}
