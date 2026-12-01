package com.endpointad.api.alert;

import com.endpointad.api.common.ApiException;
import com.endpointad.api.common.CsvEscaper;
import com.endpointad.api.common.ErrorCode;
import java.io.BufferedWriter;
import java.io.IOException;
import java.io.OutputStream;
import java.io.OutputStreamWriter;
import java.io.UncheckedIOException;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.stream.Collectors;
import org.springframework.stereotype.Service;

/** Xuất CSV cảnh báo theo bộ lọc (FR-ALT-004, §9.5): UTF-8 BOM, ≤ 100.000 dòng, chống formula injection. */
@Service
public class AlertCsvExporter {

    public static final long MAX_ROWS = 100_000;
    static final String[] HEADER_COLUMNS = {"alert_id", "scenario", "host_id", "first_ts", "last_ts", "event_count",
        "max_score", "severity", "status", "techniques", "score_source", "note"};
    private static final char BOM = '﻿';
    private static final DateTimeFormatter FILE_TS = DateTimeFormatter.ofPattern("yyyyMMddHHmm").withZone(ZoneOffset.UTC);

    private final AlertQueryService queries;
    private final Clock clock;

    public AlertCsvExporter(AlertQueryService queries, Clock clock) {
        this.queries = queries;
        this.clock = clock;
    }

    public void ensureExportable(AlertFilter filter) {
        if (queries.count(filter) > MAX_ROWS) {
            throw new ApiException(ErrorCode.EXPORT_TOO_LARGE);
        }
    }

    public String fileName(AlertFilter filter) {
        return "alerts_" + filter.scenario().value() + "_" + FILE_TS.format(clock.instant()) + ".csv";
    }

    public void write(AlertFilter filter, OutputStream out) throws IOException {
        Writer writer = new BufferedWriter(new OutputStreamWriter(out, StandardCharsets.UTF_8));
        writer.write(BOM);
        writer.write(CsvEscaper.row(HEADER_COLUMNS));
        try {
            queries.forEach(filter, "a.last_ts DESC, a.id", alert -> writeRow(writer, alert));
        } catch (UncheckedIOException e) {
            throw e.getCause();
        }
        writer.flush();
    }

    static String toRow(AlertSummary a) {
        String techniques = a.techniques().stream().map(AlertSummary.Technique::techniqueId)
                .collect(Collectors.joining(";"));
        return CsvEscaper.row(a.id().toString(), a.scenario(), a.hostId(), a.firstTs().toString(),
                a.lastTs().toString(), String.valueOf(a.eventCount()), String.valueOf(a.maxScore()), a.severity(),
                a.status(), techniques, a.scoreSource(), a.note());
    }

    private static void writeRow(Writer writer, AlertSummary alert) {
        try {
            writer.write(toRow(alert));
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }
}
