package com.endpointad.api.alertengine;

import java.util.UUID;

/** Bất thường từ luồng trực tiếp (LIVE, UPLOAD-*, phát lại) kèm ngữ cảnh để ghi cảnh báo. */
public record LiveAnomaly(AlertGrouper.Anomaly anomaly, String scenario, double tauEns, String scoreSource,
                          Long importId, UUID replaySessionId) {

    /** Khóa gom: cảnh báo phát lại không bao giờ gộp với cảnh báo nạp từ artifact. */
    record GroupKey(String scenario, UUID replaySessionId) {}

    GroupKey key() {
        return new GroupKey(scenario, replaySessionId);
    }
}
