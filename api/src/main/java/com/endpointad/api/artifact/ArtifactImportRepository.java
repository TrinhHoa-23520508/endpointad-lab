package com.endpointad.api.artifact;

import com.endpointad.api.common.JsonColumns;
import com.fasterxml.jackson.databind.JsonNode;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Clock;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

/** Bảng artifact_import. */
@Repository
public class ArtifactImportRepository {

    /** DTO ArtifactImport (API_CONTRACT §10). */
    public record ImportView(long id, String runId, String sha256, String contractVersion, boolean synthetic,
                             String status, boolean active, JsonNode counts, String error, Instant createdAt,
                             Instant finishedAt) {}

    private static final String COLUMNS = "id, run_id, sha256, contract_version, synthetic, status, active, "
            + "counts::text, error, created_at, finished_at";

    private final JdbcTemplate jdbc;
    private final JsonColumns json;
    private final Clock clock;

    public ArtifactImportRepository(JdbcTemplate jdbc, JsonColumns json, Clock clock) {
        this.jdbc = jdbc;
        this.json = json;
        this.clock = clock;
    }

    public List<ImportView> findAll() {
        return jdbc.query("SELECT " + COLUMNS + " FROM artifact_import ORDER BY id DESC", this::map);
    }

    public Optional<ImportView> findById(long id) {
        return jdbc.query("SELECT " + COLUMNS + " FROM artifact_import WHERE id = ?", this::map, id).stream()
                .findFirst();
    }

    public Optional<ImportView> findBySha(String sha256) {
        return jdbc.query("SELECT " + COLUMNS + " FROM artifact_import WHERE sha256 = ?", this::map, sha256).stream()
                .findFirst();
    }

    public List<String> importedRunIds() {
        return jdbc.queryForList("SELECT run_id FROM artifact_import WHERE status <> 'FAILED'", String.class);
    }

    public long insertPending(String runId, String sha256, JsonNode manifest, String actor) {
        Long id = jdbc.queryForObject("INSERT INTO artifact_import (run_id, sha256, contract_version, synthetic, status, "
                        + "manifest, created_by, created_at) VALUES (?, ?, ?, ?, 'PENDING', ?::jsonb, ?, ?) RETURNING id",
                Long.class, runId, sha256, manifest.path("contract_version").asText(),
                manifest.path("synthetic").asBoolean(false), json.write(manifest), actor,
                Timestamp.from(clock.instant()));
        return id == null ? 0 : id;
    }

    public void delete(long id) {
        jdbc.update("DELETE FROM artifact_import WHERE id = ?", id);
    }

    public void markRunning(long id) {
        jdbc.update("UPDATE artifact_import SET status = 'RUNNING' WHERE id = ?", id);
    }

    public void markFailed(long id, String error) {
        jdbc.update("UPDATE artifact_import SET status = 'FAILED', active = FALSE, error = ?, finished_at = ? WHERE id = ?",
                error, Timestamp.from(clock.instant()), id);
    }

    public boolean hasEvents(long id) {
        Boolean exists = jdbc.queryForObject("SELECT EXISTS (SELECT 1 FROM event WHERE import_id = ?)", Boolean.class, id);
        return Boolean.TRUE.equals(exists);
    }

    private ImportView map(ResultSet rs, int row) throws SQLException {
        return new ImportView(rs.getLong(1), rs.getString(2), rs.getString(3), rs.getString(4), rs.getBoolean(5),
                rs.getString(6), rs.getBoolean(7), json.parse(rs.getString(8)), rs.getString(9),
                rs.getTimestamp(10).toInstant(), rs.getTimestamp(11) == null ? null : rs.getTimestamp(11).toInstant());
    }
}
