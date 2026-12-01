package com.endpointad.api.upload;

import java.time.Instant;
import java.util.List;
import java.util.UUID;

/** Dòng upload_job (API_CONTRACT §8). */
public record UploadJob(UUID id, String owner, String fileName, String track, UploadJobState state, int totalRows,
                        int validRows, int invalidRows, int processedRows, List<UploadCsvScanner.RowError> errors,
                        List<String> unknownColumns, String reason, String stagedPath, Instant createdAt,
                        Instant finishedAt) {

    public static final String SCENARIO_PREFIX = "UPLOAD-";

    public record View(UUID id, String owner, String fileName, String track, UploadJobState state, int totalRows,
                       int validRows, int invalidRows, int processedRows, double progress, String scenario,
                       List<UploadCsvScanner.RowError> errors, List<String> unknownColumns, String reason,
                       Instant createdAt, Instant finishedAt) {}

    public String scenario() {
        return scenarioOf(id);
    }

    public static String scenarioOf(UUID jobId) {
        return SCENARIO_PREFIX + jobId;
    }

    public View view() {
        double progress = state == UploadJobState.COMPLETED ? 1.0
                : validRows == 0 ? 0.0 : Math.min(1.0, (double) processedRows / validRows);
        return new View(id, owner, fileName, track, state, totalRows, validRows, invalidRows, processedRows, progress,
                scenario(), errors, unknownColumns, reason, createdAt, finishedAt);
    }
}
