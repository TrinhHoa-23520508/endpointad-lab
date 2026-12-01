package com.endpointad.api.config;

import com.endpointad.api.alert.AlertSummary;
import com.endpointad.api.realtime.RealtimePublisher;
import java.util.List;
import org.springframework.stereotype.Component;

/** Dự phòng khi chưa có bản cài STOMP; bản của api-realtime đánh dấu @Primary nên được ưu tiên. */
@Component
public class NoopRealtimePublisher implements RealtimePublisher {

    @Override
    public void publishAlert(AlertChange type, AlertSummary alert) {
        // Không có broker: bỏ qua.
    }

    @Override
    public void publishEvents(List<ScoredEvent> events) {
        // Không có broker: bỏ qua.
    }

    @Override
    public void publishToTopic(String destination, Object payload) {
        // Không có broker: bỏ qua.
    }
}
