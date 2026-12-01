package com.endpointad.api.alert;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.endpointad.api.common.ApiException;
import com.endpointad.api.common.CsvEscaper;
import com.endpointad.api.common.ErrorCode;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class AlertRulesTest {

    @ParameterizedTest
    @CsvSource({"NEW,ACKNOWLEDGED,true", "NEW,RESOLVED,true", "NEW,FALSE_POSITIVE,true",
        "ACKNOWLEDGED,RESOLVED,true", "ACKNOWLEDGED,FALSE_POSITIVE,true", "ACKNOWLEDGED,NEW,false",
        "RESOLVED,NEW,false", "RESOLVED,ACKNOWLEDGED,false", "FALSE_POSITIVE,RESOLVED,false"})
    void stateMachineFollowsSrs316(AlertStatus from, AlertStatus to, boolean allowed) {
        assertThat(from.canTransitionTo(to)).isEqualTo(allowed);
    }

    @Test
    void falsePositiveRequiresNote() {
        assertThatThrownBy(() -> new AlertStatusService.StatusChange("FALSE_POSITIVE", " ").validatedTarget())
                .isInstanceOf(ApiException.class)
                .extracting(e -> ((ApiException) e).code()).isEqualTo(ErrorCode.INPUT_INVALID);
        assertThat(new AlertStatusService.StatusChange("FALSE_POSITIVE", "benign admin script").validatedTarget())
                .isEqualTo(AlertStatus.FALSE_POSITIVE);
    }

    @Test
    void rejectsUnknownStatusAndLongNote() {
        assertThatThrownBy(() -> new AlertStatusService.StatusChange("CLOSED", null).validatedTarget())
                .isInstanceOf(ApiException.class);
        assertThatThrownBy(() -> new AlertStatusService.StatusChange("RESOLVED", "x".repeat(501)).validatedTarget())
                .isInstanceOf(ApiException.class);
    }

    @Test
    void csvCellEscapesFormulaAndQuotes() {
        assertThat(CsvEscaper.cell("=SUM(A1)")).isEqualTo("'=SUM(A1)");
        assertThat(CsvEscaper.cell("+1")).isEqualTo("'+1");
        assertThat(CsvEscaper.cell("-cmd")).isEqualTo("'-cmd");
        assertThat(CsvEscaper.cell("@x")).isEqualTo("'@x");
        assertThat(CsvEscaper.cell("plain")).isEqualTo("plain");
        assertThat(CsvEscaper.cell("a,b")).isEqualTo("\"a,b\"");
        assertThat(CsvEscaper.cell("say \"hi\"")).isEqualTo("\"say \"\"hi\"\"\"");
        assertThat(CsvEscaper.cell("=1,2")).isEqualTo("\"'=1,2\"");
        assertThat(CsvEscaper.cell(null)).isEmpty();
    }

    @Test
    void csvRowUsesSection95Columns() {
        var alert = new AlertSummary(UUID.fromString("00000000-0000-0000-0000-000000000001"), "T1", "h_1",
                Instant.parse("2026-11-20T09:00:00Z"), Instant.parse("2026-11-20T09:00:30Z"), 2, 0.97, "CRITICAL",
                "NEW", "PRECOMPUTED", "xgb", false, "=HYPERLINK()",
                List.of(new AlertSummary.Technique("T1003.001", "LSASS", "Credential Access", "HIGH", "rule", null),
                        new AlertSummary.Technique("T1059.001", "PS", "Execution", "LOW", "rule", null)));
        assertThat(AlertCsvExporter.toRow(alert)).isEqualTo("00000000-0000-0000-0000-000000000001,T1,h_1,"
                + "2026-11-20T09:00:00Z,2026-11-20T09:00:30Z,2,0.97,CRITICAL,NEW,T1003.001;T1059.001,PRECOMPUTED,"
                + "'=HYPERLINK()\r\n");
        assertThat(AlertCsvExporter.HEADER_COLUMNS).hasSize(12);
    }

    @Test
    void filterRejectsLongQueryAndBadSeverity() {
        assertThatThrownBy(() -> AlertFilter.parse(raw("x".repeat(201), null))).isInstanceOf(ApiException.class);
        assertThatThrownBy(() -> AlertFilter.parse(raw(null, "HIGH,SEVERE"))).isInstanceOf(ApiException.class);
        assertThat(AlertFilter.parse(raw("lsass", "HIGH,CRITICAL")).severities()).containsExactly("HIGH", "CRITICAL");
    }

    private static AlertFilter.Raw raw(String q, String severity) {
        return new AlertFilter.Raw("T1", null, null, null, severity, null, null, null, null, q);
    }
}
