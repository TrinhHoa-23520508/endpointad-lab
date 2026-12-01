package com.endpointad.api.scoring;

import com.endpointad.api.alert.AlertSummary;
import com.endpointad.api.alertengine.AlertGrouper;
import com.endpointad.api.alertengine.AlertWriter;
import com.endpointad.api.alertengine.LiveAnomaly;
import com.endpointad.api.realtime.RealtimePublisher;
import com.endpointad.api.realtime.RealtimePublisher.ScoredEvent;
import com.endpointad.api.scoring.ScoringService.ScoringMode;
import jakarta.annotation.PreDestroy;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.function.Function;
import java.util.stream.Collectors;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Service;

/**
 * Luồng FR-ING-003..006 cho một lô: chấm điểm (chuỗi dự phòng) → lưu điểm → cảnh báo (bỏ qua UNSCORED) →
 * phát /topic/events → UNSCORED được thử lại đúng 1 lần sau 5 giây.
 */
@Service
public class EventScoringPipeline {

    public static final long RETRY_DELAY_SECONDS = 5;
    public static final String INJECTED_LIVE = "injected_live";
    private static final String HIGH = "HIGH";
    private static final Logger log = LoggerFactory.getLogger(EventScoringPipeline.class);

    /**
     * @param persistScores false cho sự kiện artifact được phát lại (bất biến, chỉ tạo cảnh báo phát lại)
     */
    public record Request(String track, List<EndpointEvent> events, ScoringMode mode, boolean persistScores,
                          boolean retryUnscored) {

        Request retryOf(List<EndpointEvent> unscored) {
            return new Request(track, unscored, mode, persistScores, false);
        }
    }

    public record Result(List<ScoreResult> results, boolean onlineFailed, List<AlertWriter.Change> alertChanges) {}

    private final ScoringService scoring;
    private final EventStore store;
    private final AlertWriter alertWriter;
    private final RealtimePublisher publisher;
    private final PrecomputedScoreRepository techniques;
    private final ScheduledExecutorService retryScheduler;

    @Autowired
    public EventScoringPipeline(ScoringService scoring, EventStore store, AlertWriter alertWriter,
                                RealtimePublisher publisher, PrecomputedScoreRepository techniques) {
        this(scoring, store, alertWriter, publisher, techniques, Executors.newSingleThreadScheduledExecutor());
    }

    EventScoringPipeline(ScoringService scoring, EventStore store, AlertWriter alertWriter,
                         RealtimePublisher publisher, PrecomputedScoreRepository techniques,
                         ScheduledExecutorService retryScheduler) {
        this.scoring = scoring;
        this.store = store;
        this.alertWriter = alertWriter;
        this.publisher = publisher;
        this.techniques = techniques;
        this.retryScheduler = retryScheduler;
    }

    public Result process(Request request) {
        if (request.events().isEmpty()) {
            return new Result(List.of(), false, List.of());
        }
        ScoringService.ScoringOutcome outcome = scoreOrUnscored(request);
        if (request.persistScores()) {
            store.saveScores(request.track(), outcome.results());
        }
        scheduleRetry(request, outcome.results());
        List<AlertWriter.Change> changes = writeAlerts(request, outcome.results());
        publisher.publishEvents(toScoredEvents(request.events(), outcome.results()));
        return new Result(outcome.results(), outcome.onlineFailed(), changes);
    }

    /** Không bao giờ để sự kiện ở PENDING: lỗi bất ngờ khi chấm → toàn lô UNSCORED (FR-ING-004). */
    private ScoringService.ScoringOutcome scoreOrUnscored(Request request) {
        try {
            return scoring.score(request.track(), request.events(), request.mode());
        } catch (RuntimeException e) {
            log.error("Scoring failed for {} events; marking UNSCORED", request.events().size(), e);
            return new ScoringService.ScoringOutcome(
                    request.events().stream().map(ev -> ScoreResult.unscored(ev.eventUid())).toList(), true);
        }
    }

    private List<AlertWriter.Change> writeAlerts(Request request, List<ScoreResult> results) {
        try {
            return alertWriter.write(anomalies(request.events(), results));
        } catch (RuntimeException e) {
            log.error("Alert write failed for {} events", request.events().size(), e);
            return List.of();
        }
    }

    private void scheduleRetry(Request request, List<ScoreResult> results) {
        if (!request.retryUnscored()) {
            return;
        }
        List<EndpointEvent> unscored = new ArrayList<>();
        for (int i = 0; i < results.size(); i++) {
            if (results.get(i).status() == ScoreResult.ScoreStatus.UNSCORED) {
                unscored.add(request.events().get(i));
            }
        }
        if (unscored.isEmpty()) {
            return;
        }
        retryScheduler.schedule(() -> {
            try {
                process(request.retryOf(unscored));
            } catch (RuntimeException e) {
                log.warn("Retry of {} UNSCORED events failed: {}", unscored.size(), e.getMessage());
            }
        }, RETRY_DELAY_SECONDS, TimeUnit.SECONDS);
    }

    private List<LiveAnomaly> anomalies(List<EndpointEvent> events, List<ScoreResult> results) {
        Map<String, EndpointEvent> byUid = events.stream()
                .collect(Collectors.toMap(EndpointEvent::eventUid, Function.identity(), (a, b) -> a));
        List<LiveAnomaly> anomalies = new ArrayList<>();
        for (ScoreResult r : results) {
            EndpointEvent e = byUid.get(r.eventUid());
            if (e == null || !r.anomalous()) {
                continue;
            }
            boolean injected = INJECTED_LIVE.equals(e.labelSource());
            AlertGrouper.Anomaly anomaly = new AlertGrouper.Anomaly(e.eventUid(), e.hostId(), e.ts(), r.ensemble(),
                    r.topModel(), techniquesOf(e, r, injected), injected);
            anomalies.add(new LiveAnomaly(anomaly, e.scenario(), r.tauEns(), r.source().name(), e.importId(),
                    e.replaySessionId()));
        }
        return anomalies;
    }

    private List<AlertSummary.Technique> techniquesOf(EndpointEvent e, ScoreResult r, boolean injected) {
        if (!injected || e.attackTechnique() == null) {
            return r.techniques();
        }
        List<AlertSummary.Technique> all = new ArrayList<>();
        all.add(techniques.catalogTechnique(e.attackTechnique(), e.attackTactic(), HIGH, "injected"));
        all.addAll(r.techniques());
        return all;
    }

    private static List<ScoredEvent> toScoredEvents(List<EndpointEvent> events, List<ScoreResult> results) {
        List<ScoredEvent> scored = new ArrayList<>(events.size());
        for (int i = 0; i < events.size(); i++) {
            EndpointEvent e = events.get(i);
            ScoreResult r = results.get(i);
            scored.add(new ScoredEvent(e.eventUid(), e.ts(), e.hostId(), e.scenario(), r.ensemble(), r.isAnomaly(),
                    r.source() == null ? null : r.source().name(), r.status().name()));
        }
        return scored;
    }

    @PreDestroy
    void shutdown() {
        retryScheduler.shutdownNow();
    }
}
