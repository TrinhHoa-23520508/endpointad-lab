package com.endpointad.api.alertengine;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.endpointad.api.alert.AlertSummary;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class SeverityAndGroupingTest {

    private static final double TAU = 0.5;
    private static final Instant T0 = Instant.parse("2026-11-20T09:00:00Z");
    private static final Duration WINDOW = Duration.ofSeconds(60);

    @ParameterizedTest
    @CsvSource({"0.5,LOW", "0.6,LOW", "0.625,MEDIUM", "0.7,MEDIUM", "0.75,HIGH", "0.8,HIGH", "0.875,CRITICAL", "1.0,CRITICAL"})
    void classifiesByMarginWithDefaultBoundaries(double score, Severity expected) {
        assertThat(SeverityClassifier.classify(score, TAU, SeverityBoundaries.DEFAULT)).isEqualTo(expected);
    }

    @Test
    void customB3MakesMargin065Critical() {
        var boundaries = new SeverityBoundaries(0.25, 0.5, 0.6);
        assertThat(SeverityClassifier.classify(0.825, TAU, boundaries)).isEqualTo(Severity.CRITICAL);
        assertThat(SeverityClassifier.classify(0.825, TAU, SeverityBoundaries.DEFAULT)).isEqualTo(Severity.HIGH);
    }

    @Test
    void rejectsUnorderedBoundaries() {
        assertThatThrownBy(() -> new SeverityBoundaries(0.5, 0.25, 0.75)).isInstanceOf(IllegalArgumentException.class);
        assertThatThrownBy(() -> new SeverityBoundaries(0, 0.5, 0.75)).isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void highConfidenceCredentialAccessBumpsToAtLeastHigh() {
        var lsass = technique("T1003.001", "Credential Access", "HIGH");
        assertThat(SeverityClassifier.applyTechniqueBump(Severity.LOW, List.of(lsass))).isEqualTo(Severity.HIGH);
        assertThat(SeverityClassifier.applyTechniqueBump(Severity.CRITICAL, List.of(lsass)))
                .isEqualTo(Severity.CRITICAL);
    }

    @Test
    void mediumConfidenceOrOtherTacticDoesNotBump() {
        var medium = technique("T1003.001", "Credential Access", "MEDIUM");
        var execution = technique("T1059.001", "Execution", "HIGH");
        assertThat(SeverityClassifier.applyTechniqueBump(Severity.LOW, List.of(medium, execution)))
                .isEqualTo(Severity.LOW);
        var lateral = technique("T1021.002", "Lateral Movement", "HIGH");
        assertThat(SeverityClassifier.applyTechniqueBump(Severity.MEDIUM, List.of(lateral))).isEqualTo(Severity.HIGH);
    }

    @Test
    void anomaliesThirtySecondsApartFormOneAlert() {
        var groups = AlertGrouper.group(List.of(anomaly("a", "h1", 0, 0.95), anomaly("b", "h1", 30, 0.99)), WINDOW);
        assertThat(groups).hasSize(1);
        assertThat(groups.get(0).members()).hasSize(2);
        assertThat(groups.get(0).maxMember().eventUid()).isEqualTo("b");
        assertThat(groups.get(0).lastTs()).isEqualTo(T0.plusSeconds(30));
    }

    @Test
    void anomaliesNinetySecondsApartFormTwoAlerts() {
        var groups = AlertGrouper.group(List.of(anomaly("a", "h1", 0, 0.95), anomaly("b", "h1", 90, 0.99)), WINDOW);
        assertThat(groups).hasSize(2);
    }

    @Test
    void chainedAnomaliesStayInOneGroupAndHostsAreSeparated() {
        var groups = AlertGrouper.group(List.of(anomaly("c", "h1", 100, 0.91), anomaly("a", "h1", 0, 0.95),
                anomaly("b", "h1", 50, 0.92), anomaly("x", "h2", 10, 0.93)), WINDOW);
        assertThat(groups).hasSize(2);
        assertThat(groups.get(0).hostId()).isEqualTo("h1");
        assertThat(groups.get(0).members()).extracting(AlertGrouper.Anomaly::eventUid).containsExactly("a", "b", "c");
    }

    @Test
    void mergedTechniquesKeepHighestConfidence() {
        var low = new AlertGrouper.Anomaly("a", "h1", T0, 0.95, "xgb",
                List.of(technique("T1003.001", "Credential Access", "LOW")), false);
        var high = new AlertGrouper.Anomaly("b", "h1", T0.plusSeconds(5), 0.96, "xgb",
                List.of(technique("T1003.001", "Credential Access", "HIGH")), true);
        var group = AlertGrouper.group(List.of(low, high), WINDOW).get(0);
        assertThat(group.techniques()).singleElement().extracting(AlertSummary.Technique::confidence).isEqualTo("HIGH");
        assertThat(group.injected()).isTrue();
    }

    private static AlertGrouper.Anomaly anomaly(String uid, String host, int offsetSeconds, double score) {
        return new AlertGrouper.Anomaly(uid, host, T0.plusSeconds(offsetSeconds), score, "xgb", List.of(), false);
    }

    private static AlertSummary.Technique technique(String id, String tactic, String confidence) {
        return new AlertSummary.Technique(id, "n", tactic, confidence, "rule", null);
    }
}
