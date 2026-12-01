package com.endpointad.api.upload;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

/** Bảng upload_job + xóa dữ liệu kịch bản UPLOAD-&lt;jobId&gt;. */
@Repository
public class UploadJobRepository {

    private static final String COLUMNS = "id, owner, file_name, track, state, total_rows, valid_rows, invalid_rows, "
            + "processed_rows, errors, unknown_columns, reason, staged_path, created_at, finished_at";
    private static final TypeReference<List<UploadCsvScanner.RowError>> ERRORS = new TypeReference<>() {};
    private static final TypeReference<List<String>> STRINGS = new TypeReference<>() {};

    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;

    public UploadJobRepository(JdbcTemplate jdbc, ObjectMapper mapper) {
        this.jdbc = jdbc;
        this.mapper = mapper;
    }

    public void insert(UploadJob j) {
        jdbc.update("INSERT INTO upload_job (" + COLUMNS + ") VALUES (?,?,?,?,?,?,?,?,?,?::jsonb,?::jsonb,?,?,?,?)",
                j.id(), j.owner(), j.fileName(), j.track(), j.state().name(), j.totalRows(), j.validRows(),
                j.invalidRows(), j.processedRows(), json(j.errors()), json(j.unknownColumns()), j.reason(),
                j.stagedPath(), ts(j.createdAt()), ts(j.finishedAt()));
    }

    public void update(UploadJob j) {
        jdbc.update("UPDATE upload_job SET track = ?, state = ?, total_rows = ?, valid_rows = ?, invalid_rows = ?, "
                        + "processed_rows = ?, errors = ?::jsonb, unknown_columns = ?::jsonb, reason = ?, "
                        + "finished_at = ? WHERE id = ?",
                j.track(), j.state().name(), j.totalRows(), j.validRows(), j.invalidRows(), j.processedRows(),
                json(j.errors()), json(j.unknownColumns()), j.reason(), ts(j.finishedAt()), j.id());
    }

    public Optional<UploadJob> find(UUID id) {
        return jdbc.query("SELECT " + COLUMNS + " FROM upload_job WHERE id = ?", this::map, id).stream().findFirst();
    }

    public List<UploadJob> list(String ownerOrNull) {
        if (ownerOrNull == null) {
            return jdbc.query("SELECT " + COLUMNS + " FROM upload_job ORDER BY created_at DESC", this::map);
        }
        return jdbc.query("SELECT " + COLUMNS + " FROM upload_job WHERE owner = ? ORDER BY created_at DESC",
                this::map, ownerOrNull);
    }

    public Optional<UploadJob> oldestQueued() {
        return jdbc.query("SELECT " + COLUMNS + " FROM upload_job WHERE state = 'QUEUED' ORDER BY created_at LIMIT 1",
                this::map).stream().findFirst();
    }

    public int failInterrupted(Instant now) {
        return jdbc.update("UPDATE upload_job SET state = 'FAILED', reason = 'INTERRUPTED', finished_at = ? "
                + "WHERE state = 'RUNNING'", ts(now));
    }

    public List<UploadJob> createdBefore(Instant cutoff) {
        return jdbc.query("SELECT " + COLUMNS + " FROM upload_job WHERE created_at < ? AND state <> 'RUNNING'",
                this::map, ts(cutoff));
    }

    /** Sau xóa, truy vấn kịch bản UPLOAD-&lt;jobId&gt; trả 0 dòng (FR-UPL-003). */
    @Transactional
    public void deleteWithData(UUID id) {
        String scenario = UploadJob.scenarioOf(id);
        jdbc.update("DELETE FROM alert WHERE scenario = ?", scenario);
        jdbc.update("DELETE FROM event WHERE upload_job_id = ? OR scenario = ?", id, scenario);
        jdbc.update("DELETE FROM upload_job WHERE id = ?", id);
    }

    private UploadJob map(ResultSet rs, int rowNum) throws SQLException {
        return new UploadJob(rs.getObject("id", UUID.class), rs.getString("owner"), rs.getString("file_name"),
                rs.getString("track"), UploadJobState.valueOf(rs.getString("state")), rs.getInt("total_rows"),
                rs.getInt("valid_rows"), rs.getInt("invalid_rows"), rs.getInt("processed_rows"),
                parse(rs.getString("errors"), ERRORS), parse(rs.getString("unknown_columns"), STRINGS),
                rs.getString("reason"), rs.getString("staged_path"), instant(rs.getTimestamp("created_at")),
                instant(rs.getTimestamp("finished_at")));
    }

    private static Timestamp ts(Instant instant) {
        return instant == null ? null : Timestamp.from(instant);
    }

    private static Instant instant(Timestamp ts) {
        return ts == null ? null : ts.toInstant();
    }

    private String json(Object value) {
        try {
            return mapper.writeValueAsString(value);
        } catch (JsonProcessingException e) {
            throw new IllegalStateException(e);
        }
    }

    private <T> List<T> parse(String json, TypeReference<List<T>> type) {
        try {
            return json == null ? List.of() : mapper.readValue(json, type);
        } catch (JsonProcessingException e) {
            return List.of();
        }
    }
}
