package com.endpointad.api.upload;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.endpointad.api.common.ApiException;
import com.endpointad.api.common.ErrorCode;
import java.io.IOException;
import java.io.StringReader;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class UploadCsvTest {

    private static final Instant NOW = Instant.parse("2026-11-29T00:00:00Z");
    private static final String HEADER = "ts,host_id,os_family,log_channel,event_code,command_line,extra\n";

    private static UploadCsvScanner.Report scan(String csv, String track, List<Long> validRows) throws IOException {
        return UploadCsvScanner.scan(new StringReader(csv), track, NOW, (row, e) -> validRows.add(row));
    }

    @Test
    void csvReaderHandlesBomQuotesAndEmbeddedNewlines() throws IOException {
        CsvReader reader = new CsvReader(new StringReader("﻿a,b\r\n\"x,1\",\"multi\nline \"\"q\"\"\"\n"));
        assertThat(reader.next()).containsExactly("a", "b");
        assertThat(reader.next()).containsExactly("x,1", "multi\nline \"q\"");
        assertThat(reader.next()).isNull();
    }

    @Test
    void validFileIsAcceptedAndUnknownColumnsListed() throws IOException {
        List<Long> rows = new ArrayList<>();
        UploadCsvScanner.Report report = scan(HEADER
                + "2026-11-20T09:00:00Z,h_1,windows,sysmon,1,\"cmd /c a,b\",z\n"
                + "1763629200000,h_1,windows,sysmon,3,,z\n", null, rows);
        assertThat(report.missingColumns()).isEmpty();
        assertThat(report.unknownColumns()).containsExactly("extra");
        assertThat(report.track()).isEqualTo("W");
        assertThat(report.validRows()).isEqualTo(2);
        assertThat(rows).containsExactly(2L, 3L);
        assertThat(report.rejectedByErrorRate(UploadService.MAX_INVALID_RATIO)).isFalse();
    }

    @Test
    void missingTsColumnIsReportedByName() throws IOException {
        UploadCsvScanner.Report report = scan("host_id,os_family,log_channel,event_code\nh,windows,sysmon,1\n", "W",
                new ArrayList<>());
        assertThat(report.missingColumns()).containsExactly("ts");
    }

    @Test
    void moreThanTwentyPercentInvalidRowsRejects() throws IOException {
        StringBuilder csv = new StringBuilder(HEADER);
        for (int i = 0; i < 7; i++) {
            csv.append("2026-11-20T09:00:00Z,h_1,windows,sysmon,1,,\n");
        }
        for (int i = 0; i < 3; i++) {
            csv.append("not-a-date,h_1,windows,sysmon,1,,\n");
        }
        UploadCsvScanner.Report report = scan(csv.toString(), "W", new ArrayList<>());
        assertThat(report.invalidRows()).isEqualTo(3);
        assertThat(report.errors()).first().satisfies(e -> {
            assertThat(e.row()).isEqualTo(9);
            assertThat(e.field()).isEqualTo("ts");
        });
        assertThat(report.rejectedByErrorRate(UploadService.MAX_INVALID_RATIO)).isTrue();
    }

    @Test
    void osFamilyMismatchWithTrackIsRowError() throws IOException {
        UploadCsvScanner.Report report = scan(HEADER + "2026-11-20T09:00:00Z,h_1,linux,ebpf,1,,\n", "W",
                new ArrayList<>());
        assertThat(report.validRows()).isZero();
        assertThat(report.errors()).extracting(UploadCsvScanner.RowError::field).contains("os_family");
    }

    @Test
    void jobStateMachine() {
        assertThat(UploadJobState.VALIDATING.transitionTo(UploadJobState.QUEUED)).isEqualTo(UploadJobState.QUEUED);
        assertThat(UploadJobState.QUEUED.transitionTo(UploadJobState.RUNNING)).isEqualTo(UploadJobState.RUNNING);
        assertThat(UploadJobState.RUNNING.transitionTo(UploadJobState.FAILED)).isEqualTo(UploadJobState.FAILED);
        assertThat(UploadJobState.RUNNING.deletable()).isFalse();
        assertThat(UploadJobState.COMPLETED.deletable()).isTrue();
        assertThatThrownBy(() -> UploadJobState.COMPLETED.transitionTo(UploadJobState.RUNNING))
                .isInstanceOfSatisfying(ApiException.class,
                        e -> assertThat(e.code()).isEqualTo(ErrorCode.JOB_INVALID_STATE));
    }
}
