package com.endpointad.api.alertengine;

import com.endpointad.api.alert.AlertSummary;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

/**
 * Trạng thái một dòng alert trong luồng trực tiếp. create/extend là hàm thuần (FR-ING-005, §6.1:
 * NEW/ACKNOWLEDGED + bất thường mới cùng host trong khoảng gom → cập nhật last_ts, event_count, max_score).
 */
public record AlertState(UUID id, String scenario, String hostId, Instant firstTs, Instant lastTs, int eventCount,
                         double maxScore, String maxEventUid, Severity severity, String status, String scoreSource,
                         String topModel, boolean injected, List<AlertSummary.Technique> techniques, String note,
                         Long importId, UUID replaySessionId) {

    public static final String STATUS_NEW = "NEW";

    public static AlertState create(UUID id, AlertGrouper.Group group, LiveAnomaly context,
                                    SeverityBoundaries boundaries) {
        AlertGrouper.Anomaly max = group.maxMember();
        List<AlertSummary.Technique> techniques = group.techniques();
        Severity severity = SeverityClassifier.classifyAlert(max.score(), context.tauEns(), boundaries, techniques);
        return new AlertState(id, context.scenario(), group.hostId(), group.firstTs(), group.lastTs(),
                group.members().size(), max.score(), max.eventUid(), severity, STATUS_NEW, context.scoreSource(),
                max.topModel(), group.injected(), techniques, null, context.importId(), context.replaySessionId());
    }

    /** Mức độ không bao giờ hạ khi mở rộng (BR-11: gán khi tạo; chỉ nâng theo điểm/technique mới). */
    public AlertState extend(AlertGrouper.Group group, int newMembers, LiveAnomaly context,
                             SeverityBoundaries boundaries) {
        AlertGrouper.Anomaly max = group.maxMember();
        boolean higher = max.score() > maxScore;
        List<AlertSummary.Technique> all = new ArrayList<>(techniques);
        all.addAll(group.techniques());
        List<AlertSummary.Technique> merged = TechniqueMerger.merge(all);
        Severity candidate = SeverityClassifier.classifyAlert(Math.max(maxScore, max.score()), context.tauEns(),
                boundaries, merged);
        Instant newLast = group.lastTs().isAfter(lastTs) ? group.lastTs() : lastTs;
        Instant newFirst = group.firstTs().isBefore(firstTs) ? group.firstTs() : firstTs;
        return new AlertState(id, scenario, hostId, newFirst, newLast, eventCount + newMembers,
                higher ? max.score() : maxScore, higher ? max.eventUid() : maxEventUid,
                candidate.compareTo(severity) > 0 ? candidate : severity, status,
                higher ? context.scoreSource() : scoreSource, higher ? max.topModel() : topModel,
                injected || group.injected(), merged, note, importId, replaySessionId);
    }

    public AlertSummary toSummary() {
        return new AlertSummary(id, scenario, hostId, firstTs, lastTs, eventCount, maxScore, severity.name(), status,
                scoreSource, topModel, injected, note, techniques);
    }
}
