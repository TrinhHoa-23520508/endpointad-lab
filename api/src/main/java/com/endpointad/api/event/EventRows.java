package com.endpointad.api.event;

import com.endpointad.api.common.Scenario;
import java.sql.ResultSet;
import java.sql.SQLException;
import org.springframework.jdbc.core.RowMapper;

/** Cột và ánh xạ event → EventView (một nơi). */
public final class EventRows {

    public static final String COLUMNS = "e.event_uid, e.ts, e.host_id, e.os_family, e.log_channel, "
            + "e.event_category, e.event_code, e.\"user\", e.process_name, e.parent_process_name, e.command_line, "
            + "e.target, e.outcome, e.num_args, e.raw_message, e.scenario, e.label_source, e.score_status, "
            + "e.ensemble, e.is_anomaly, e.score_source, e.label, e.attack_technique";

    public static final RowMapper<EventView> MAPPER = EventRows::map;

    private EventRows() {
    }

    private static EventView map(ResultSet rs, int row) throws SQLException {
        String scenario = rs.getString("scenario");
        boolean revealLabel = Scenario.ARTIFACT_TRACKS.containsKey(scenario);
        return new EventView(rs.getString("event_uid"), rs.getTimestamp("ts").toInstant(), rs.getString("host_id"),
                rs.getString("os_family"), rs.getString("log_channel"), rs.getString("event_category"),
                rs.getString("event_code"), rs.getString("user"), rs.getString("process_name"),
                rs.getString("parent_process_name"), rs.getString("command_line"), rs.getString("target"),
                rs.getString("outcome"), (Integer) rs.getObject("num_args"), rs.getString("raw_message"), scenario,
                rs.getString("label_source"), rs.getString("score_status"), (Double) rs.getObject("ensemble"),
                (Boolean) rs.getObject("is_anomaly"), rs.getString("score_source"),
                revealLabel ? shortToInt(rs.getObject("label")) : null,
                revealLabel ? rs.getString("attack_technique") : null);
    }

    private static Integer shortToInt(Object value) {
        return value instanceof Number n ? n.intValue() : null;
    }
}
