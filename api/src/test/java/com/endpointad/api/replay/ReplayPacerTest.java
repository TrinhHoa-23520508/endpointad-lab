package com.endpointad.api.replay;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class ReplayPacerTest {

    private static final Instant T0 = Instant.parse("2026-11-20T09:00:00Z");

    private static List<Instant> everyMillis(int count, long stepMs) {
        List<Instant> timeline = new ArrayList<>();
        for (int i = 0; i < count; i++) {
            timeline.add(T0.plusMillis(i * stepMs));
        }
        return timeline;
    }

    @Test
    void denseDataFollowsDeltaTOverSpeed() {
        List<Instant> timeline = everyMillis(1000, 100);
        ReplayPacer.Step step = ReplayPacer.advance(timeline, new ReplayPacer.Position(0, T0, 0), 100, 10);
        assertThat(step.next().simTime()).isEqualTo(T0.plusMillis(1000));
        assertThat(step.count()).isEqualTo(11);
    }

    @Test
    void sparseDataAtHundredXStillEmitsAtLeastHundredPerSecond() {
        List<Instant> timeline = everyMillis(5000, 60_000);
        ReplayPacer.Position position = new ReplayPacer.Position(0, T0, 0);
        int emitted = 0;
        for (int tick = 0; tick < 10; tick++) {
            ReplayPacer.Step step = ReplayPacer.advance(timeline, position, 100, 100);
            emitted += step.count();
            position = step.next();
        }
        assertThat(emitted).isGreaterThanOrEqualTo(100);
        assertThat(position.simTime()).isEqualTo(timeline.get(position.cursor() - 1));
    }

    @Test
    void neverPassesEndOfTimeline() {
        List<Instant> timeline = everyMillis(5, 1);
        ReplayPacer.Step step = ReplayPacer.advance(timeline, new ReplayPacer.Position(0, T0, 0), 10_000, 100);
        assertThat(step.next().cursor()).isEqualTo(5);
    }

    @Test
    void seekFiftyPercentPicksNearestEvent() {
        assertThat(ReplayPacer.seekIndex(10, 50)).isEqualTo(5);
        assertThat(ReplayPacer.seekIndex(10, 100)).isEqualTo(9);
        assertThat(ReplayPacer.seekIndex(10, 0)).isZero();
    }
}
