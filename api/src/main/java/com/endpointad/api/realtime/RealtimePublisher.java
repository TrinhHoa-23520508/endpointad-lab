package com.endpointad.api.realtime;

import com.endpointad.api.alert.AlertSummary;
import java.time.Instant;
import java.util.List;

/**
 * Hợp đồng phát STOMP (Bảng 83). api-realtime cài đặt (có throttle /topic/events ≤ 4 lần/giây);
 * package khác (ví dụ đổi trạng thái cảnh báo ở api-core) chỉ gọi interface này.
 */
public interface RealtimePublisher {

    enum AlertChange { CREATED, UPDATED }

    record ScoredEvent(String eventUid, Instant ts, String hostId, String scenario, Double ensemble,
                       Boolean isAnomaly, String scoreSource, String scoreStatus) {}

    void publishAlert(AlertChange type, AlertSummary alert);

    void publishEvents(List<ScoredEvent> events);

    void publishToTopic(String destination, Object payload);
}
