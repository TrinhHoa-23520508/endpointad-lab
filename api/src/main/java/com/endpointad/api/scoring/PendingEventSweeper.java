package com.endpointad.api.scoring;

import com.endpointad.api.scoring.ScoringService.ScoringMode;
import java.time.Clock;
import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.ArrayList;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

/** Lưới an toàn FR-ING-004: sự kiện mới kẹt PENDING > 30 giây được chấm lại một lần (timeout lô, không phải đường thời gian thực). */
@Component
public class PendingEventSweeper {

    public static final Duration STALE_AFTER = Duration.ofSeconds(30);
    private static final int MAX_PER_SWEEP = ScoringService.MAX_ML_BATCH;
    private static final Logger log = LoggerFactory.getLogger(PendingEventSweeper.class);

    private final EventStore store;
    private final EventScoringPipeline pipeline;
    private final Clock clock;

    public PendingEventSweeper(EventStore store, EventScoringPipeline pipeline, Clock clock) {
        this.store = store;
        this.pipeline = pipeline;
        this.clock = clock;
    }

    @Scheduled(fixedDelay = 30_000, initialDelay = 30_000)
    public void rescoreStalePending() {
        List<EndpointEvent> stale = store.findStalePending(clock.instant().minus(STALE_AFTER), MAX_PER_SWEEP);
        if (stale.isEmpty()) {
            return;
        }
        log.warn("Rescoring {} events stuck in PENDING", stale.size());
        Map<String, List<EndpointEvent>> byTrack = new LinkedHashMap<>();
        stale.forEach(e -> byTrack.computeIfAbsent(e.track(), k -> new ArrayList<>()).add(e));
        byTrack.forEach((track, events) -> {
            try {
                pipeline.process(new EventScoringPipeline.Request(track, events, ScoringMode.ONLINE_BATCH, true, false));
            } catch (RuntimeException e) {
                log.error("Rescoring of {} PENDING events failed", events.size(), e);
            }
        });
    }
}
