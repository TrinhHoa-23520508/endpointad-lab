package com.endpointad.api.replay;

import com.endpointad.api.scoring.ScoringService.ScoringMode;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

/** Dòng replay_session (API_CONTRACT §7). Không đổi trạng thái trực tiếp: dùng ReplayState.apply. */
public record ReplaySession(UUID id, String owner, String scenario, String track, int speed, ScoringMode scoringMode,
                            ReplayState state, int cursor, int total, Instant simTime, long importId,
                            List<Injection> injections, Instant createdAt, Instant stoppedAt) {

    public record Injection(String attackScenarioId, String techniqueId, String targetHostId, Instant simTime,
                            List<String> eventUids) {}

    public record View(UUID id, String owner, String scenario, String track, int speed, ScoringMode scoringMode,
                       ReplayState state, int cursor, int total, double progress, Instant simTime, Instant createdAt,
                       List<Injection> injections) {}

    public View view() {
        double progress = total == 0 ? 0 : Math.min(1.0, (double) cursor / total);
        return new View(id, owner, scenario, track, speed, scoringMode, state, cursor, total, progress, simTime,
                createdAt, injections);
    }

    public ReplaySession withState(ReplayState newState, Instant now) {
        Instant stopped = newState.isTerminal() && stoppedAt == null ? now : stoppedAt;
        return new ReplaySession(id, owner, scenario, track, speed, scoringMode, newState, cursor, total, simTime,
                importId, injections, createdAt, stopped);
    }

    public ReplaySession withPosition(int newCursor, Instant newSimTime) {
        return new ReplaySession(id, owner, scenario, track, speed, scoringMode, state, newCursor, total, newSimTime,
                importId, injections, createdAt, stoppedAt);
    }

    public ReplaySession withSpeed(int newSpeed) {
        return new ReplaySession(id, owner, scenario, track, newSpeed, scoringMode, state, cursor, total, simTime,
                importId, injections, createdAt, stoppedAt);
    }

    public ReplaySession withInjection(Injection injection) {
        List<Injection> all = new ArrayList<>(injections);
        all.add(injection);
        return new ReplaySession(id, owner, scenario, track, speed, scoringMode, state, cursor, total, simTime,
                importId, List.copyOf(all), createdAt, stoppedAt);
    }
}
