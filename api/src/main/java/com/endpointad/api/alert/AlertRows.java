package com.endpointad.api.alert;

import com.endpointad.api.common.JsonColumns;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.JsonNode;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.stereotype.Component;

/** Ánh xạ bảng alert → AlertSummary; định nghĩa cột và điều kiện "sự kiện thuộc cảnh báo" một nơi. */
@Component
public class AlertRows {

    public static final String COLUMNS = "a.id, a.scenario, a.host_id, a.first_ts, a.last_ts, a.event_count, "
            + "a.max_score, a.severity, a.status, a.score_source, a.top_model, a.injected, a.note, a.techniques::text";

    /** Sự kiện e thuộc cảnh báo a: qua event.alert_id hoặc alert_event (cảnh báo phát lại). */
    public static final String EVENT_IN_ALERT =
            "(e.alert_id = a.id OR e.event_uid IN (SELECT ae.event_uid FROM alert_event ae WHERE ae.alert_id = a.id))";

    /** Như trên với tham số :alertId. */
    public static final String EVENT_IN_ALERT_PARAM = "(e.alert_id = :alertId OR e.event_uid IN "
            + "(SELECT ae.event_uid FROM alert_event ae WHERE ae.alert_id = :alertId))";

    private static final TypeReference<List<AlertSummary.Technique>> TECHNIQUES = new TypeReference<>() { };

    private final JsonColumns json;

    public AlertRows(JsonColumns json) {
        this.json = json;
    }

    public RowMapper<AlertSummary> mapper() {
        return this::map;
    }

    public List<AlertSummary.Technique> techniques(String raw) {
        JsonNode node = json.parse(raw);
        if (node == null || !node.isArray()) {
            return List.of();
        }
        return json.mapper().convertValue(node, TECHNIQUES);
    }

    private AlertSummary map(ResultSet rs, int row) throws SQLException {
        return new AlertSummary(rs.getObject(1, UUID.class), rs.getString(2), rs.getString(3),
                rs.getTimestamp(4).toInstant(), rs.getTimestamp(5).toInstant(), rs.getInt(6), rs.getDouble(7),
                rs.getString(8), rs.getString(9), rs.getString(10), rs.getString(11), rs.getBoolean(12),
                rs.getString(13), techniques(rs.getString(14)));
    }
}
