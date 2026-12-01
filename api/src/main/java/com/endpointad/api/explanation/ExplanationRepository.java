package com.endpointad.api.explanation;

import com.endpointad.api.scoring.MlDtos;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

/** Đọc ngữ cảnh cảnh báo cho /explain và cache bảng explanation. */
@Repository
public class ExplanationRepository {

    private static final int MAX_EVENTS = 20;
    private static final String ALERT_EVENTS = "(SELECT event_uid FROM event WHERE alert_id = ? "
            + "UNION SELECT event_uid FROM alert_event WHERE alert_id = ?)";

    public record AlertContext(UUID id, String scenario, String hostId, String severity, double maxScore,
                               String firstTs, String lastTs, int eventCount, String maxEventUid,
                               String techniquesJson) {}

    public record Stored(String llmTextJson, String promptVersion, String llmModel, Double faithfulness,
                         java.time.Instant createdAt) {}

    private final JdbcTemplate jdbc;

    public ExplanationRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public Optional<AlertContext> alert(UUID id) {
        return jdbc.query("SELECT id, scenario, host_id, severity, max_score, first_ts, last_ts, event_count, "
                + "max_event_uid, techniques::text FROM alert WHERE id = ?", (rs, i) -> new AlertContext(
                rs.getObject(1, UUID.class), rs.getString(2), rs.getString(3), rs.getString(4), rs.getDouble(5),
                rs.getTimestamp(6).toInstant().toString(), rs.getTimestamp(7).toInstant().toString(), rs.getInt(8),
                rs.getString(9), rs.getString(10)), id).stream().findFirst();
    }

    /** Sự kiện đã ẩn danh của cảnh báo, không raw_message, không nhãn (ML_SERVICE_CONTRACT §3). */
    public List<MlDtos.MlEvent> events(UUID alertId) {
        return jdbc.query("SELECT event_uid, ts, host_id, os_family, log_channel, event_code, event_category, "
                        + "\"user\", process_name, parent_process_name, command_line, target, outcome, num_args "
                        + "FROM event WHERE event_uid IN " + ALERT_EVENTS + " ORDER BY ts LIMIT " + MAX_EVENTS,
                ExplanationRepository::mapEvent, alertId, alertId);
    }

    public List<MlDtos.ShapItem> shap(String eventUid) {
        if (eventUid == null) {
            return List.of();
        }
        return jdbc.query("SELECT feature, label_vi, value, contribution FROM shap_value WHERE event_uid = ? "
                + "ORDER BY rank LIMIT 5", (rs, i) -> {
                    double value = rs.getDouble(3);
                    return new MlDtos.ShapItem(rs.getString(1), rs.getString(2), rs.wasNull() ? null : value,
                            rs.getDouble(4));
                }, eventUid);
    }

    /** Cache: bản ghi của chính cảnh báo trước, rồi bản tính sẵn (top-50) khớp theo event_uid thuộc cảnh báo. */
    public Optional<Stored> cached(UUID alertId) {
        return jdbc.query("SELECT llm_text::text, prompt_version, llm_model, faithfulness, created_at FROM explanation "
                        + "WHERE alert_id = ? OR (precomputed AND event_uid IN " + ALERT_EVENTS + ") "
                        + "ORDER BY (alert_id = ?) DESC NULLS LAST, created_at DESC LIMIT 1",
                ExplanationRepository::mapStored, alertId, alertId, alertId, alertId).stream().findFirst();
    }

    public Stored insert(UUID alertId, String eventUid, String llmTextJson, MlDtos.ExplainResponse r,
                         double faithfulness, String actor) {
        return jdbc.queryForObject("INSERT INTO explanation (alert_id, event_uid, llm_text, prompt_version, llm_model, "
                        + "faithfulness, tokens, latency_ms, precomputed, created_by) "
                        + "VALUES (?, ?, ?::jsonb, ?, ?, ?, ?, ?, FALSE, ?) "
                        + "RETURNING llm_text::text, prompt_version, llm_model, faithfulness, created_at",
                ExplanationRepository::mapStored, alertId, eventUid, llmTextJson, r.promptVersion(), r.llmModel(),
                faithfulness, r.tokens(), r.latencyMs(), actor);
    }

    private static Stored mapStored(ResultSet rs, int rowNum) throws SQLException {
        double faith = rs.getDouble(4);
        return new Stored(rs.getString(1), rs.getString(2), rs.getString(3), rs.wasNull() ? null : faith,
                rs.getTimestamp(5).toInstant());
    }

    private static MlDtos.MlEvent mapEvent(ResultSet rs, int rowNum) throws SQLException {
        int numArgs = rs.getInt(14);
        Integer boxed = rs.wasNull() ? null : numArgs;
        return new MlDtos.MlEvent(rs.getString(1), rs.getTimestamp(2).toInstant().toString(), rs.getString(3),
                rs.getString(4), rs.getString(5), rs.getString(6), rs.getString(7), rs.getString(8), rs.getString(9),
                rs.getString(10), rs.getString(11), rs.getString(12), rs.getString(13), boxed);
    }
}
