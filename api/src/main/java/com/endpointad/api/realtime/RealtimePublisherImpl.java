package com.endpointad.api.realtime;

import com.endpointad.api.alert.AlertSummary;
import java.util.List;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.annotation.Primary;
import org.springframework.messaging.simp.SimpMessagingTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

/** Phát STOMP (Bảng 83). /topic/events được gom và xả mỗi 250 ms → tối đa 4 thông điệp/giây (FR-ING-006). */
@Primary
@Component
public class RealtimePublisherImpl implements RealtimePublisher {

    static final long FLUSH_INTERVAL_MS = 250;
    static final String EVENTS_TOPIC = "/topic/events";
    static final String ALERTS_TOPIC = "/topic/alerts";
    private static final int MAX_BATCH_SIZE = 1000;
    private static final int MAX_BUFFERED = 20_000;
    private static final Logger log = LoggerFactory.getLogger(RealtimePublisherImpl.class);

    private final SimpMessagingTemplate messaging;
    private final EventBatchBuffer buffer = new EventBatchBuffer(MAX_BATCH_SIZE, MAX_BUFFERED);

    public RealtimePublisherImpl(SimpMessagingTemplate messaging) {
        this.messaging = messaging;
    }

    public record AlertMessage(String type, AlertSummary alert) {}

    public record EventsMessage(List<ScoredEvent> batch) {}

    @Override
    public void publishAlert(AlertChange type, AlertSummary alert) {
        publishToTopic(ALERTS_TOPIC, new AlertMessage(type.name(), alert));
    }

    @Override
    public void publishEvents(List<ScoredEvent> events) {
        buffer.add(events);
    }

    @Override
    public void publishToTopic(String destination, Object payload) {
        try {
            messaging.convertAndSend(destination, payload);
        } catch (RuntimeException e) {
            log.warn("STOMP publish to {} failed: {}", destination, e.getMessage());
        }
    }

    @Scheduled(fixedRate = FLUSH_INTERVAL_MS)
    public void flushEvents() {
        List<ScoredEvent> batch = buffer.drain();
        if (!batch.isEmpty()) {
            publishToTopic(EVENTS_TOPIC, new EventsMessage(batch));
        }
    }
}
