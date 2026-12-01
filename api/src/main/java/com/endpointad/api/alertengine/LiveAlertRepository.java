package com.endpointad.api.alertengine;

import com.endpointad.api.alert.AlertSummary;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

/** Truy cập bảng alert / alert_event cho luồng trực tiếp. */
@Repository
public class LiveAlertRepository {

    private static final String COLUMNS = "id, scenario, host_id, first_ts, last_ts, event_count, max_score, "
            + "max_event_uid, severity, status, score_source, top_model, injected, techniques, note, import_id, "
            + "replay_session_id";
    private static final TypeReference<List<AlertSummary.Technique>> TECHNIQUES = new TypeReference<>() {};

    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;

    public LiveAlertRepository(JdbcTemplate jdbc, ObjectMapper mapper) {
        this.jdbc = jdbc;
        this.mapper = mapper;
    }

    public Optional<AlertState> findLatestOpen(String scenario, String hostId, UUID replaySessionId) {
        List<AlertState> rows = jdbc.query("SELECT " + COLUMNS + " FROM alert WHERE scenario = ? AND host_id = ? "
                        + "AND replay_session_id IS NOT DISTINCT FROM ? AND status IN ('NEW','ACKNOWLEDGED') "
                        + "ORDER BY last_ts DESC LIMIT 1 FOR UPDATE",
                this::map, scenario, hostId, replaySessionId);
        return rows.stream().findFirst();
    }

    public void insert(AlertState a) {
        jdbc.update("INSERT INTO alert (" + COLUMNS + ") VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?::jsonb,?,?,?)",
                a.id(), a.scenario(), a.hostId(), Timestamp.from(a.firstTs()), Timestamp.from(a.lastTs()),
                a.eventCount(), a.maxScore(), a.maxEventUid(), a.severity().name(), a.status(), a.scoreSource(),
                a.topModel(), a.injected(), json(a.techniques()), a.note(), a.importId(), a.replaySessionId());
    }

    public void update(AlertState a) {
        jdbc.update("UPDATE alert SET first_ts = ?, last_ts = ?, event_count = ?, max_score = ?, max_event_uid = ?, "
                        + "severity = ?, score_source = ?, top_model = ?, injected = ?, techniques = ?::jsonb, "
                        + "version = version + 1, updated_at = now() WHERE id = ?",
                Timestamp.from(a.firstTs()), Timestamp.from(a.lastTs()), a.eventCount(), a.maxScore(),
                a.maxEventUid(), a.severity().name(), a.scoreSource(), a.topModel(), a.injected(),
                json(a.techniques()), a.id());
    }

    /**
     * Liên kết sự kiện; trả số liên kết mới (sự kiện đã thuộc cảnh báo không bị đếm lại). event.alert_id chỉ đặt cho
     * sự kiện không thuộc artifact (split NULL) để không đụng dữ liệu bất biến của artifact.
     */
    public int link(UUID alertId, List<String> eventUids) {
        int added = 0;
        for (int[] batch : jdbc.batchUpdate("INSERT INTO alert_event (alert_id, event_uid) VALUES (?, ?) "
                + "ON CONFLICT DO NOTHING", eventUids, 500, (ps, uid) -> {
                    ps.setObject(1, alertId);
                    ps.setString(2, uid);
                })) {
            for (int count : batch) {
                added += Math.max(count, 0);
            }
        }
        jdbc.update("UPDATE event SET alert_id = ? WHERE event_uid = ANY(?) AND alert_id IS NULL "
                        + "AND split IS NULL",
                ps -> {
                    ps.setObject(1, alertId);
                    ps.setArray(2, ps.getConnection().createArrayOf("varchar", eventUids.toArray()));
                });
        return added;
    }

    private AlertState map(ResultSet rs, int rowNum) throws SQLException {
        long importId = rs.getLong("import_id");
        Long boxedImport = rs.wasNull() ? null : importId;
        return new AlertState(rs.getObject("id", UUID.class), rs.getString("scenario"), rs.getString("host_id"),
                rs.getTimestamp("first_ts").toInstant(), rs.getTimestamp("last_ts").toInstant(),
                rs.getInt("event_count"), rs.getDouble("max_score"), rs.getString("max_event_uid"),
                Severity.valueOf(rs.getString("severity")), rs.getString("status"), rs.getString("score_source"),
                rs.getString("top_model"), rs.getBoolean("injected"), parse(rs.getString("techniques")),
                rs.getString("note"), boxedImport, rs.getObject("replay_session_id", UUID.class));
    }

    private String json(List<AlertSummary.Technique> techniques) {
        try {
            return mapper.writeValueAsString(techniques);
        } catch (JsonProcessingException e) {
            throw new IllegalStateException(e);
        }
    }

    private List<AlertSummary.Technique> parse(String json) {
        try {
            return json == null ? List.of() : mapper.readValue(json, TECHNIQUES);
        } catch (JsonProcessingException e) {
            return List.of();
        }
    }
}
