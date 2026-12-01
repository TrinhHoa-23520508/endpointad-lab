package com.endpointad.api.alert;

import java.time.Instant;
import java.util.List;
import java.util.UUID;

/** DTO cảnh báo dùng chung REST (api-core) và STOMP /topic/alerts (api-realtime). Xem docs/contracts/API_CONTRACT.md §3. */
public record AlertSummary(
        UUID id,
        String scenario,
        String hostId,
        Instant firstTs,
        Instant lastTs,
        int eventCount,
        double maxScore,
        String severity,
        String status,
        String scoreSource,
        String topModel,
        boolean injected,
        String note,
        List<Technique> techniques) {

    public record Technique(String techniqueId, String name, String tactic, String confidence, String source, String url) {}
}
