package com.endpointad.api.replay;

import com.endpointad.api.common.ApiException;
import com.endpointad.api.common.AuditService;
import com.endpointad.api.common.ErrorCode;
import com.endpointad.api.realtime.RealtimePublisher;
import com.endpointad.api.replay.ReplayState.Command;
import com.endpointad.api.scoring.ActiveModelRepository;
import com.endpointad.api.scoring.EndpointEvent;
import com.endpointad.api.scoring.EventScoringPipeline;
import com.endpointad.api.scoring.EventStore;
import com.endpointad.api.scoring.ScoringService.ScoringMode;
import com.endpointad.api.system.CurrentActor;
import com.fasterxml.jackson.databind.JsonNode;
import jakarta.annotation.PreDestroy;
import java.time.Clock;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.UnaryOperator;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;

/** Điều khiển phiên phát lại (FR-RPL-001..003): tạo, Play/Pause/Stop/Seek/Speed, chèn tấn công, tự hủy. */
@Service
public class ReplayService {

    public static final Set<String> SCENARIOS = Set.of("T1", "T2", "T3");
    public static final Set<Integer> SPEEDS = Set.of(1, 10, 50, 100);
    public static final int MAX_PLAYING_PER_USER = 1;
    public static final int MAX_PLAYING_SYSTEM = 2;
    public static final Duration RETENTION_AFTER_STOP = Duration.ofHours(2);
    private static final Logger log = LoggerFactory.getLogger(ReplayService.class);

    public record CreateRequest(String scenario, Integer speed, String scoringMode, String split) {}

    private final ReplaySessionRepository sessions;
    private final ReplaySourceRepository source;
    private final ActiveModelRepository activeModels;
    private final EventStore eventStore;
    private final AuditService audit;
    private final Clock clock;
    private final ReplayRunner.Dependencies runnerDeps;
    private final Map<UUID, ReplayRunner> runners = new ConcurrentHashMap<>();

    public ReplayService(ReplaySessionRepository sessions, ReplaySourceRepository source,
                         ActiveModelRepository activeModels, EventStore eventStore, EventScoringPipeline pipeline,
                         RealtimePublisher publisher, AuditService audit, Clock clock) {
        this.sessions = sessions;
        this.source = source;
        this.activeModels = activeModels;
        this.eventStore = eventStore;
        this.audit = audit;
        this.clock = clock;
        this.runnerDeps = new ReplayRunner.Dependencies(source, pipeline, sessions, publisher, clock);
    }

    public ReplaySession create(CreateRequest request, CurrentActor actor) {
        if (request.split() != null && !ReplaySourceRepository.TEST_SPLIT.equals(request.split())) {
            throw new ApiException(ErrorCode.REPLAY_SOURCE_FORBIDDEN);
        }
        String scenario = request.scenario();
        if (scenario == null || !SCENARIOS.contains(scenario)) {
            throw new ApiException(ErrorCode.REPLAY_SOURCE_FORBIDDEN, "Chỉ phát lại split test của T1/T2/T3");
        }
        int speed = validSpeed(request.speed());
        ScoringMode mode = parseMode(request.scoringMode());
        long importId = activeModels.activeImport()
                .orElseThrow(() -> ApiException.invalid("scenario", "no active artifact")).id();
        int total = source.countTestEvents(importId, scenario);
        if (total == 0) {
            throw ApiException.invalid("scenario", "no test events for " + scenario);
        }
        String track = source.trackOf(importId, scenario).orElseThrow();
        ReplaySession session = new ReplaySession(UUID.randomUUID(), actor.username(), scenario, track, speed, mode,
                ReplayState.READY, 0, total, null, importId, List.of(), clock.instant(), null);
        sessions.insert(session);
        audit.record(actor.username(), "REPLAY_CREATE", "replay_session:" + session.id(), null, session.view());
        return session;
    }

    public List<ReplaySession> list(CurrentActor actor) {
        return sessions.list(actor.admin() ? null : actor.username()).stream().map(this::live).toList();
    }

    public ReplaySession get(UUID id, CurrentActor actor) {
        return live(owned(id, actor));
    }

    public ReplaySession play(UUID id, CurrentActor actor) {
        ReplaySession current = live(owned(id, actor));
        current.state().apply(Command.PLAY);
        if (current.state() != ReplayState.PLAYING) {
            enforcePlayingLimits(current.owner());
        }
        ReplayRunner runner = runnerFor(current);
        ReplaySession updated = runner.apply(s -> s.withState(s.state().apply(Command.PLAY), clock.instant()));
        runner.start();
        return updated;
    }

    public ReplaySession pause(UUID id, CurrentActor actor) {
        return command(id, actor, Command.PAUSE, UnaryOperator.identity());
    }

    public ReplaySession stop(UUID id, CurrentActor actor) {
        return command(id, actor, Command.STOP, UnaryOperator.identity());
    }

    public ReplaySession seek(UUID id, Double seekPercent, CurrentActor actor) {
        if (seekPercent == null || seekPercent < 0 || seekPercent > 100) {
            throw ApiException.invalid("seekPercent", "must be 0..100");
        }
        ReplaySession current = live(owned(id, actor));
        current.state().apply(Command.SEEK);
        ReplayRunner runner = runnerFor(current);
        ReplaySourceRepository.Timeline timeline = runner.timeline();
        int index = ReplayPacer.seekIndex(timeline.size(), seekPercent);
        return runner.apply(s -> s.withState(s.state().apply(Command.SEEK), clock.instant())
                .withPosition(index, timeline.timestamps().get(index)));
    }

    public ReplaySession speed(UUID id, Integer speed, CurrentActor actor) {
        int valid = validSpeed(speed);
        return command(id, actor, Command.SPEED, s -> s.withSpeed(valid));
    }

    public ReplaySession inject(UUID id, String attackScenarioId, String targetHostId, CurrentActor actor) {
        ReplaySession current = live(owned(id, actor));
        current.state().apply(Command.INJECT);
        if (!AttackLibrary.WINDOWS_TRACK.equals(current.track())) {
            throw new ApiException(ErrorCode.REPLAY_INJECT_UNSUPPORTED);
        }
        if (targetHostId == null || !source.hostExists(current.importId(), current.scenario(), targetHostId)) {
            throw ApiException.invalid("targetHostId", "not a host of this scenario");
        }
        JsonNode attack = library(current.importId()).find(attackScenarioId == null ? "" : attackScenarioId)
                .orElseThrow(() -> ApiException.invalid("attackScenarioId", "unknown attack scenario"));
        ReplayRunner runner = runnerFor(current);
        ReplaySession snapshot = runner.snapshot();
        List<EndpointEvent> events = AttackLibrary.buildEvents(attack, new AttackLibrary.InjectionTarget(
                snapshot.id(), snapshot.scenario(), snapshot.importId(), targetHostId,
                snapshot.simTime() != null ? snapshot.simTime() : runner.timeline().timestamps().get(0),
                snapshot.injections().size() + 1));
        eventStore.insertNew(events);
        runner.addInjected(events);
        ReplaySession.Injection injection = new ReplaySession.Injection(attackScenarioId,
                attack.path("technique_id").asText(null), targetHostId, events.isEmpty() ? null : events.get(0).ts(),
                events.stream().map(EndpointEvent::eventUid).toList());
        ReplaySession updated = runner.apply(s -> s.withInjection(injection));
        audit.record(actor.username(), "REPLAY_INJECT", "replay_session:" + id, null, injection);
        return updated;
    }

    public List<AttackLibrary.Entry> attackLibrary() {
        return activeModels.activeImport().map(a -> library(a.id()).entries()).orElse(List.of());
    }

    public List<String> hosts(String scenario) {
        if (scenario == null || !SCENARIOS.contains(scenario)) {
            throw ApiException.invalid("scenario", "must be T1|T2|T3");
        }
        return activeModels.activeImport().map(a -> source.hosts(a.id(), scenario)).orElse(List.of());
    }

    @EventListener(ApplicationReadyEvent.class)
    public void pauseOrphanedSessions() {
        int paused = sessions.pauseAllPlaying();
        if (paused > 0) {
            log.info("Paused {} replay sessions left PLAYING by a previous run", paused);
        }
    }

    @Scheduled(fixedDelay = 300_000, initialDelay = 60_000)
    public void deleteExpiredSessions() {
        for (UUID id : sessions.findExpired(clock.instant().minus(RETENTION_AFTER_STOP))) {
            runners.remove(id);
            sessions.deleteWithData(id);
        }
    }

    @PreDestroy
    void shutdown() {
        runners.values().forEach(ReplayRunner::shutdown);
    }

    private ReplaySession command(UUID id, CurrentActor actor, Command command, UnaryOperator<ReplaySession> change) {
        ReplaySession current = live(owned(id, actor));
        ReplayState target = current.state().apply(command);
        ReplayRunner runner = runners.get(id);
        if (runner == null) {
            ReplaySession updated = change.apply(current.withState(target, clock.instant()));
            sessions.update(updated);
            return updated;
        }
        return runner.apply(s -> change.apply(s.withState(s.state().apply(command), clock.instant())));
    }

    private void enforcePlayingLimits(String owner) {
        List<ReplaySession> playing = runners.values().stream().map(ReplayRunner::snapshot)
                .filter(s -> s.state() == ReplayState.PLAYING).toList();
        if (playing.stream().filter(s -> s.owner().equals(owner)).count() >= MAX_PLAYING_PER_USER) {
            throw new ApiException(ErrorCode.REPLAY_INVALID_STATE, "Mỗi người chỉ chạy 1 phiên phát lại");
        }
        if (playing.size() >= MAX_PLAYING_SYSTEM) {
            throw new ApiException(ErrorCode.REPLAY_INVALID_STATE, "Hệ thống chỉ chạy tối đa 2 phiên phát lại");
        }
    }

    private synchronized ReplayRunner runnerFor(ReplaySession session) {
        return runners.computeIfAbsent(session.id(), id -> new ReplayRunner(session,
                source.timeline(session.importId(), session.scenario()), runnerDeps, runners::remove));
    }

    private ReplaySession live(ReplaySession stored) {
        ReplayRunner runner = runners.get(stored.id());
        return runner == null ? stored : runner.snapshot();
    }

    private ReplaySession owned(UUID id, CurrentActor actor) {
        ReplaySession session = sessions.find(id).orElseThrow(() -> ApiException.notFound("phiên phát lại"));
        if (!actor.canAccess(session.owner())) {
            throw new ApiException(ErrorCode.ACCESS_DENIED);
        }
        return session;
    }

    private AttackLibrary library(long importId) {
        return new AttackLibrary(source.attackLibrary(importId)
                .orElseThrow(() -> ApiException.notFound("attack_library")));
    }

    private static int validSpeed(Integer speed) {
        if (speed == null || !SPEEDS.contains(speed)) {
            throw ApiException.invalid("speed", "must be 1|10|50|100");
        }
        return speed;
    }

    private static ScoringMode parseMode(String mode) {
        if ("PRECOMPUTED".equals(mode)) {
            return ScoringMode.PRECOMPUTED;
        }
        if (mode == null || "ONLINE".equals(mode)) {
            return ScoringMode.ONLINE;
        }
        throw ApiException.invalid("scoringMode", "must be ONLINE|PRECOMPUTED");
    }
}
