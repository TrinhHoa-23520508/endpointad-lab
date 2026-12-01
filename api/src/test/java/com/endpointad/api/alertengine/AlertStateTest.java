package com.endpointad.api.alertengine;

import static org.assertj.core.api.Assertions.assertThat;

import com.endpointad.api.alert.AlertSummary;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class AlertStateTest {

    private static final Instant T0 = Instant.parse("2026-11-20T09:00:00Z");
    private static final double TAU = 0.9;
    private static final Duration WINDOW = Duration.ofSeconds(60);
    private static final AlertSummary.Technique LSASS = new AlertSummary.Technique("T1003.001", "LSASS Memory",
            "Credential Access", "HIGH", "injected", "https://attack.mitre.org/techniques/T1003/001/");

    private static AlertGrouper.Anomaly anomaly(String uid, int offsetSeconds, double score,
                                                List<AlertSummary.Technique> techniques) {
        return new AlertGrouper.Anomaly(uid, "h_1", T0.plusSeconds(offsetSeconds), score, "xgb", techniques, false);
    }

    private static LiveAnomaly context() {
        return new LiveAnomaly(anomaly("x", 0, 0.95, List.of()), "LIVE", TAU, "ONLINE", null, null);
    }

    @Test
    void anomaliesThirtySecondsApartFormOneAlert() {
        List<AlertGrouper.Group> groups = AlertGrouper.group(
                List.of(anomaly("a", 0, 0.95, List.of()), anomaly("b", 30, 0.96, List.of())), WINDOW);
        assertThat(groups).hasSize(1);
        AlertState state = AlertState.create(UUID.randomUUID(), groups.get(0), context(), SeverityBoundaries.DEFAULT);
        assertThat(state.eventCount()).isEqualTo(2);
        assertThat(state.status()).isEqualTo("NEW");
        assertThat(state.maxEventUid()).isEqualTo("b");
    }

    @Test
    void anomaliesNinetySecondsApartFormTwoAlerts() {
        List<AlertGrouper.Group> groups = AlertGrouper.group(
                List.of(anomaly("a", 0, 0.95, List.of()), anomaly("b", 90, 0.96, List.of())), WINDOW);
        assertThat(groups).hasSize(2);
    }

    @Test
    void severityFollowsMarginAndTechniqueBump() {
        AlertGrouper.Group low = AlertGrouper.group(List.of(anomaly("a", 0, 0.91, List.of())), WINDOW).get(0);
        assertThat(AlertState.create(UUID.randomUUID(), low, context(), SeverityBoundaries.DEFAULT).severity())
                .isEqualTo(Severity.LOW);
        AlertGrouper.Group bumped = AlertGrouper.group(List.of(anomaly("a", 0, 0.91, List.of(LSASS))), WINDOW).get(0);
        assertThat(AlertState.create(UUID.randomUUID(), bumped, context(), SeverityBoundaries.DEFAULT).severity())
                .isEqualTo(Severity.HIGH);
    }

    @Test
    void extendUpdatesCountsAndNeverLowersSeverity() {
        AlertGrouper.Group first = AlertGrouper.group(List.of(anomaly("a", 0, 0.99, List.of())), WINDOW).get(0);
        AlertState created = AlertState.create(UUID.randomUUID(), first, context(), SeverityBoundaries.DEFAULT);
        assertThat(created.severity()).isEqualTo(Severity.CRITICAL);
        AlertGrouper.Group second = AlertGrouper.group(List.of(anomaly("b", 40, 0.91, List.of(LSASS))), WINDOW).get(0);

        AlertState extended = created.extend(second, 1, context(), SeverityBoundaries.DEFAULT);

        assertThat(extended.eventCount()).isEqualTo(2);
        assertThat(extended.lastTs()).isEqualTo(T0.plusSeconds(40));
        assertThat(extended.maxScore()).isEqualTo(0.99);
        assertThat(extended.severity()).isEqualTo(Severity.CRITICAL);
        assertThat(extended.techniques()).extracting(AlertSummary.Technique::techniqueId).containsExactly("T1003.001");
    }
}
