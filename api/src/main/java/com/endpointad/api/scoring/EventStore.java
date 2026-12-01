package com.endpointad.api.scoring;

import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.sql.Types;
import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

/** Ghi sự kiện mới (LIVE, UPLOAD-*, chèn khi phát lại) và kết quả chấm điểm trực tuyến vào DB. */
@Repository
public class EventStore {

    private static final String INSERT_EVENT = "INSERT INTO event (event_uid, import_id, ts, host_id, os_family, "
            + "log_channel, event_category, event_code, \"user\", process_name, parent_process_name, command_line, "
            + "target, outcome, num_args, raw_message, label, label_source, attack_technique, attack_tactic, "
            + "scenario, track, score_status, replay_session_id, upload_job_id) "
            + "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,'PENDING',?,?) ON CONFLICT (event_uid) DO NOTHING";
    public static final String EVENT_COLUMNS = "event_uid, ts, host_id, os_family, log_channel, event_category, "
            + "event_code, \"user\", process_name, parent_process_name, command_line, target, outcome, num_args, "
            + "raw_message, label, label_source, attack_technique, attack_tactic, scenario, track, import_id, "
            + "replay_session_id, upload_job_id";
    private static final int BATCH = 500;

    private final JdbcTemplate jdbc;
    private final ActiveModelRepository activeModels;

    public EventStore(JdbcTemplate jdbc, ActiveModelRepository activeModels) {
        this.jdbc = jdbc;
        this.activeModels = activeModels;
    }

    /** Chèn idempotent theo event_uid (NFR-REL-002); trả các uid thực sự được thêm. */
    @Transactional
    public Set<String> insertNew(List<EndpointEvent> events) {
        Set<String> inserted = new LinkedHashSet<>();
        int[][] counts = jdbc.batchUpdate(INSERT_EVENT, events, BATCH, EventStore::bindEvent);
        int index = 0;
        for (int[] batch : counts) {
            for (int count : batch) {
                if (count != 0) {
                    inserted.add(events.get(index).eventUid());
                }
                index++;
            }
        }
        return inserted;
    }

    public Set<String> existing(List<String> eventUids) {
        if (eventUids.isEmpty()) {
            return Set.of();
        }
        return new LinkedHashSet<>(jdbc.query("SELECT event_uid FROM event WHERE event_uid = ANY(?)",
                ps -> ps.setArray(1, PrecomputedScoreRepository.toArray(ps, eventUids)),
                (rs, i) -> rs.getString(1)));
    }

    /** Lưu Prediction ONLINE + cập nhật cột tóm tắt của sự kiện mới (không đụng sự kiện bất biến của artifact). */
    @Transactional
    public void saveScores(String track, List<ScoreResult> results) {
        Map<String, Double> taus = activeModels.modelTaus(track);
        List<Object[]> predictions = new ArrayList<>();
        List<Object[]> candidates = new ArrayList<>();
        List<Object[]> shap = new ArrayList<>();
        for (ScoreResult r : results) {
            if (r.source() != ScoreResult.ScoreSource.ONLINE) {
                continue;
            }
            r.scores().forEach((model, norm) -> predictions.add(new Object[] {r.eventUid(), model,
                    r.rawScores().get(model), norm, isAnomaly(r, model, norm, taus), "ONLINE"}));
            for (int i = 0; i < Math.min(3, r.techniques().size()); i++) {
                var t = r.techniques().get(i);
                candidates.add(new Object[] {r.eventUid(), i + 1, t.techniqueId(), t.confidence(), t.source()});
            }
            for (int i = 0; i < r.shapTop5().size(); i++) {
                var s = r.shapTop5().get(i);
                shap.add(new Object[] {r.eventUid(), ActiveModelRepository.ENSEMBLE, i + 1, s.feature(), s.labelVi(),
                        s.value(), s.contribution()});
            }
        }
        jdbc.batchUpdate("INSERT INTO prediction (event_uid, model_id, score_raw, score_norm, is_anomaly, "
                + "score_source) VALUES (?,?,?,?,?,?)", predictions);
        jdbc.batchUpdate("INSERT INTO attack_candidate (event_uid, rank, technique_id, confidence, source) "
                + "VALUES (?,?,?,?,?) ON CONFLICT (event_uid, rank) DO NOTHING", candidates);
        jdbc.batchUpdate("INSERT INTO shap_value (event_uid, model_id, rank, feature, label_vi, value, contribution) "
                + "VALUES (?,?,?,?,?,?,?) ON CONFLICT (event_uid, rank) DO NOTHING", shap);
        jdbc.batchUpdate("UPDATE event SET score_status = ?, ensemble = ?, is_anomaly = ?, score_source = ? "
                        + "WHERE event_uid = ?", results, BATCH, (ps, r) -> {
                    ps.setString(1, r.status().name());
                    ps.setObject(2, r.ensemble(), Types.DOUBLE);
                    ps.setObject(3, r.isAnomaly(), Types.BOOLEAN);
                    ps.setString(4, r.source() == null ? null : r.source().name());
                    ps.setString(5, r.eventUid());
                });
    }

    /**
     * Sự kiện mới (không thuộc artifact) còn PENDING quá hạn. Bỏ qua sự kiện chèn của phiên phát lại: chúng chờ thời
     * gian mô phỏng mới được phát.
     */
    public List<EndpointEvent> findStalePending(Instant createdBefore, int limit) {
        return jdbc.query("SELECT " + EVENT_COLUMNS + " FROM event WHERE score_status = 'PENDING' AND split IS NULL "
                        + "AND replay_session_id IS NULL AND created_at < ? ORDER BY created_at LIMIT ?",
                (rs, i) -> mapRow(rs), Timestamp.from(createdBefore), limit);
    }

    public static EndpointEvent mapRow(ResultSet rs) throws SQLException {
        int numArgs = rs.getInt("num_args");
        Integer boxedArgs = rs.wasNull() ? null : numArgs;
        int label = rs.getInt("label");
        Integer boxedLabel = rs.wasNull() ? null : label;
        long importId = rs.getLong("import_id");
        Long boxedImport = rs.wasNull() ? null : importId;
        return new EndpointEvent(rs.getString("event_uid"), rs.getTimestamp("ts").toInstant(), rs.getString("host_id"),
                rs.getString("os_family"), rs.getString("log_channel"), rs.getString("event_category"),
                rs.getString("event_code"), rs.getString("user"), rs.getString("process_name"),
                rs.getString("parent_process_name"), rs.getString("command_line"), rs.getString("target"),
                rs.getString("outcome"), boxedArgs, rs.getString("raw_message"), boxedLabel,
                rs.getString("label_source"), rs.getString("attack_technique"), rs.getString("attack_tactic"),
                rs.getString("scenario"), rs.getString("track"), boxedImport,
                rs.getObject("replay_session_id", UUID.class), rs.getObject("upload_job_id", UUID.class));
    }

    private static boolean isAnomaly(ScoreResult r, String model, Double norm, Map<String, Double> taus) {
        if (ActiveModelRepository.ENSEMBLE.equals(model)) {
            return Boolean.TRUE.equals(r.isAnomaly());
        }
        Double tau = taus.get(model);
        return tau != null && norm != null && norm >= tau;
    }

    private static void bindEvent(PreparedStatement ps, EndpointEvent e) throws SQLException {
        ps.setString(1, e.eventUid());
        ps.setObject(2, e.importId(), Types.BIGINT);
        ps.setTimestamp(3, Timestamp.from(e.ts()));
        ps.setString(4, e.hostId());
        ps.setString(5, e.osFamily());
        ps.setString(6, e.logChannel());
        ps.setString(7, e.eventCategory());
        ps.setString(8, e.eventCode());
        ps.setString(9, e.user());
        ps.setString(10, e.processName());
        ps.setString(11, e.parentProcessName());
        ps.setString(12, e.commandLine());
        ps.setString(13, e.target());
        ps.setString(14, e.outcome());
        ps.setObject(15, e.numArgs(), Types.INTEGER);
        ps.setString(16, e.rawMessage());
        ps.setObject(17, e.label(), Types.SMALLINT);
        ps.setString(18, e.labelSource());
        ps.setString(19, e.attackTechnique());
        ps.setString(20, e.attackTactic());
        ps.setString(21, e.scenario());
        ps.setString(22, e.track());
        ps.setObject(23, e.replaySessionId(), Types.OTHER);
        ps.setObject(24, e.uploadJobId(), Types.OTHER);
    }
}
