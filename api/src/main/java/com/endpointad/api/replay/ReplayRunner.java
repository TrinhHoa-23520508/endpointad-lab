package com.endpointad.api.replay;

import com.endpointad.api.realtime.RealtimePublisher;
import com.endpointad.api.replay.ReplaySourceRepository.Timeline;
import com.endpointad.api.scoring.EndpointEvent;
import com.endpointad.api.scoring.EventScoringPipeline;
import com.endpointad.api.scoring.ScoreResult;
import com.endpointad.api.scoring.ScoringService.ScoringMode;
import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;
import java.util.UUID;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.function.Consumer;
import java.util.function.UnaryOperator;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

/**
 * Bộ phát của một phiên (FR-RPL-001): một luồng lập lịch riêng, mỗi 100 ms phát các sự kiện tới hạn theo
 * ReplayPacer vào EventScoringPipeline; Pause có hiệu lực ở tick kế tiếp (≤ 1 giây).
 */
public class ReplayRunner {

    public static final long TICK_MS = 100;
    static final long PUBLISH_INTERVAL_MS = 1000;
    private static final Logger log = LoggerFactory.getLogger(ReplayRunner.class);

    public record Update(ReplaySession.View session, long latencyMs, List<String> missedInjected) {}

    public record Dependencies(ReplaySourceRepository source, EventScoringPipeline pipeline,
                               ReplaySessionRepository sessions, RealtimePublisher publisher, Clock clock) {}

    private record Batch(List<String> artifactUids, List<EndpointEvent> injected, boolean finished) {}

    private final Object lock = new Object();
    private final Dependencies deps;
    private final Timeline timeline;
    private final Consumer<UUID> onTerminal;
    private final PriorityQueue<EndpointEvent> pendingInjected =
            new PriorityQueue<>(Comparator.comparing(EndpointEvent::ts));
    private final List<String> missedInjected = new ArrayList<>();
    private ReplaySession session;
    private double credit;
    private long lastTickMillis;
    private long lastPublishMillis;
    private long lastLatencyMs;
    private ScheduledExecutorService executor;

    public ReplayRunner(ReplaySession session, Timeline timeline, Dependencies deps, Consumer<UUID> onTerminal) {
        this.session = session;
        this.timeline = timeline;
        this.deps = deps;
        this.onTerminal = onTerminal;
        this.lastTickMillis = deps.clock().millis();
    }

    public ReplaySession snapshot() {
        synchronized (lock) {
            return session;
        }
    }

    public Timeline timeline() {
        return timeline;
    }

    /** Áp lệnh dưới khóa; trả phiên mới. Phiên chuyển sang PLAYING được đặt lại đồng hồ tick. */
    public ReplaySession apply(UnaryOperator<ReplaySession> change) {
        ReplaySession updated;
        synchronized (lock) {
            ReplayState before = session.state();
            session = change.apply(session);
            if (session.state() == ReplayState.PLAYING && before != ReplayState.PLAYING) {
                lastTickMillis = deps.clock().millis();
            }
            updated = session;
        }
        deps.sessions().update(updated);
        publish(updated);
        if (updated.state().isTerminal()) {
            shutdown();
            onTerminal.accept(updated.id());
        }
        return updated;
    }

    public void addInjected(List<EndpointEvent> events) {
        synchronized (lock) {
            pendingInjected.addAll(events);
        }
    }

    public synchronized void start() {
        if (executor == null) {
            executor = Executors.newSingleThreadScheduledExecutor(r -> {
                Thread t = new Thread(r, "replay-" + session.id());
                t.setDaemon(true);
                return t;
            });
            executor.scheduleWithFixedDelay(this::safeTick, TICK_MS, TICK_MS, TimeUnit.MILLISECONDS);
        }
    }

    public synchronized void shutdown() {
        if (executor != null) {
            executor.shutdownNow();
            executor = null;
        }
    }

    private void safeTick() {
        try {
            tick();
        } catch (RuntimeException e) {
            log.error("Replay tick failed for session {}", session.id(), e);
        }
    }

    void tick() {
        Batch batch = nextBatch();
        if (batch == null) {
            return;
        }
        long started = deps.clock().millis();
        process(batch);
        lastLatencyMs = deps.clock().millis() - started;
        if (batch.finished()) {
            apply(s -> s.state() == ReplayState.PLAYING ? s.withState(ReplayState.FINISHED, deps.clock().instant()) : s);
            return;
        }
        long now = deps.clock().millis();
        if (now - lastPublishMillis >= PUBLISH_INTERVAL_MS) {
            ReplaySession current = snapshot();
            deps.sessions().update(current);
            publish(current);
        }
    }

    private Batch nextBatch() {
        synchronized (lock) {
            long now = deps.clock().millis();
            long elapsed = now - lastTickMillis;
            lastTickMillis = now;
            if (session.state() != ReplayState.PLAYING) {
                return null;
            }
            Instant simTime = session.simTime() != null ? session.simTime() : firstTs();
            ReplayPacer.Step step = ReplayPacer.advance(timeline.timestamps(),
                    new ReplayPacer.Position(session.cursor(), simTime, credit), elapsed, session.speed());
            credit = step.next().credit();
            Instant newSimTime = step.next().simTime();
            List<EndpointEvent> injected = new ArrayList<>();
            while (!pendingInjected.isEmpty() && !pendingInjected.peek().ts().isAfter(newSimTime)) {
                injected.add(pendingInjected.poll());
            }
            session = session.withPosition(step.next().cursor(), newSimTime);
            boolean finished = step.next().cursor() >= timeline.size() && pendingInjected.isEmpty();
            List<String> uids = List.copyOf(timeline.eventUids().subList(step.from(), step.to()));
            return new Batch(uids, injected, finished);
        }
    }

    private void process(Batch batch) {
        ReplaySession s = snapshot();
        List<EndpointEvent> artifactEvents = deps.source().fetch(batch.artifactUids()).stream()
                .map(e -> e.withContext(s.scenario(), s.track(), s.importId(), s.id(), null))
                .toList();
        if (!artifactEvents.isEmpty()) {
            deps.pipeline().process(new EventScoringPipeline.Request(s.track(), artifactEvents, s.scoringMode(),
                    false, true));
        }
        if (!batch.injected().isEmpty()) {
            EventScoringPipeline.Result result = deps.pipeline().process(new EventScoringPipeline.Request(
                    s.track(), batch.injected(), ScoringMode.ONLINE, true, true));
            List<String> missed = result.results().stream().filter(r -> !r.anomalous())
                    .map(ScoreResult::eventUid).toList();
            synchronized (lock) {
                missedInjected.addAll(missed);
            }
        }
    }

    private Instant firstTs() {
        return timeline.size() == 0 ? deps.clock().instant() : timeline.timestamps().get(0);
    }

    private void publish(ReplaySession current) {
        lastPublishMillis = deps.clock().millis();
        List<String> missed;
        synchronized (lock) {
            missed = List.copyOf(missedInjected);
        }
        deps.publisher().publishToTopic("/topic/replay/" + current.id(),
                new Update(current.view(), lastLatencyMs, missed));
    }
}
