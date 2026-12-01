package com.endpointad.api.upload;

import com.endpointad.api.common.ApiException.FieldError;
import com.endpointad.api.ingest.RawEventParser;
import com.endpointad.api.scoring.EndpointEvent;
import java.io.IOException;
import java.io.Reader;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * Quét tệp CSV upload (DR-02, FR-UPL-001): kiểm cột bắt buộc, từng dòng, đếm lỗi (giữ ≤ 100 lỗi đầu), tự nhận track
 * theo os_family dòng hợp lệ đầu tiên khi không chỉ định. Số dòng báo lỗi = số dòng trong tệp (tiêu đề là dòng 1).
 */
public final class UploadCsvScanner {

    public static final int MAX_ROWS = 200_000;
    public static final int MAX_REPORTED_ERRORS = 100;

    public record RowError(long row, String field, String reason) {}

    public record Report(List<String> missingColumns, List<String> unknownColumns, String track, int totalRows,
                         int validRows, int invalidRows, List<RowError> errors, boolean tooManyRows) {

        public boolean rejectedByErrorRate(double maxInvalidRatio) {
            return validRows == 0 || (totalRows > 0 && (double) invalidRows / totalRows > maxInvalidRatio);
        }
    }

    @FunctionalInterface
    public interface ValidRowSink {
        void accept(long rowNumber, EndpointEvent event) throws IOException;
    }

    private UploadCsvScanner() {
    }

    public static Report scan(Reader input, String requestedTrack, Instant now, ValidRowSink sink) throws IOException {
        CsvReader csv = new CsvReader(input);
        List<String> header = csv.next();
        if (header == null) {
            return new Report(RawEventParser.REQUIRED, List.of(), requestedTrack, 0, 0, 0, List.of(), false);
        }
        List<String> columns = header.stream().map(String::trim).toList();
        List<String> missing = RawEventParser.REQUIRED.stream().filter(c -> !columns.contains(c)).toList();
        List<String> unknown = columns.stream().filter(c -> !RawEventParser.KNOWN.contains(c) && !c.isEmpty()).toList();
        if (!missing.isEmpty()) {
            return new Report(missing, unknown, requestedTrack, 0, 0, 0, List.of(), false);
        }
        String track = requestedTrack;
        int total = 0;
        int valid = 0;
        List<RowError> errors = new ArrayList<>();
        List<String> row;
        long rowNumber = 1;
        while ((row = csv.next()) != null) {
            rowNumber++;
            total++;
            if (total > MAX_ROWS) {
                return new Report(List.of(), unknown, track, total, valid, total - valid, errors, true);
            }
            Map<String, String> fields = toMap(columns, row);
            fields.remove("event_uid");
            if (track == null) {
                track = RawEventParser.trackOf(fields.getOrDefault("os_family", "").trim());
            }
            RawEventParser.Parsed parsed = RawEventParser.parse(fields, track, now);
            if (parsed.valid() && track != null) {
                valid++;
                sink.accept(rowNumber, parsed.event());
            } else {
                for (FieldError e : parsed.errors()) {
                    if (errors.size() < MAX_REPORTED_ERRORS) {
                        errors.add(new RowError(rowNumber, e.field(), e.reason()));
                    }
                }
            }
        }
        return new Report(List.of(), unknown, track, total, valid, total - valid, errors, false);
    }

    private static Map<String, String> toMap(List<String> columns, List<String> row) {
        Map<String, String> fields = new HashMap<>();
        for (int i = 0; i < Math.min(columns.size(), row.size()); i++) {
            fields.put(columns.get(i), row.get(i));
        }
        return fields;
    }
}
