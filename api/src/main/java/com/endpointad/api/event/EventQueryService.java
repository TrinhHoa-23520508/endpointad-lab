package com.endpointad.api.event;

import com.endpointad.api.common.ApiException;
import com.fasterxml.jackson.annotation.JsonUnwrapped;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Service;

/** GET /events/{uid} và /events/{uid}/context (FR-ALT-002). */
@Service
public class EventQueryService {

    public static final int CONTEXT_SIZE = 10;

    /** Điểm một mô hình cho sự kiện. */
    public record PredictionView(String modelId, Double scoreRaw, double scoreNorm, boolean isAnomaly,
                                 String scoreSource) {}

    /** Technique ứng viên (BR-12: luôn có nguồn + tin cậy). */
    public record CandidateView(int rank, String techniqueId, String name, String tactic, String confidence,
                                String source, String url) {}

    /** EventView + predictions + attackCandidates. */
    public record EventDetail(@JsonUnwrapped EventView event, List<PredictionView> predictions,
                              List<CandidateView> attackCandidates) {}

    /** Ngữ cảnh ±10 sự kiện cùng host. */
    public record EventContext(List<EventView> before, EventView event, List<EventView> after) {}

    private final NamedParameterJdbcTemplate jdbc;

    public EventQueryService(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public EventView find(String uid) {
        return jdbc.query("SELECT " + EventRows.COLUMNS + " FROM event e WHERE e.event_uid = :uid",
                Map.of("uid", uid), EventRows.MAPPER).stream().findFirst()
                .orElseThrow(() -> ApiException.notFound("sự kiện"));
    }

    public EventDetail detail(String uid) {
        return new EventDetail(find(uid), predictions(uid), candidates(uid));
    }

    public EventContext context(String uid) {
        EventView event = find(uid);
        Map<String, Object> params = Map.of("uid", uid, "host", event.hostId(), "scenario", event.scenario(),
                "ts", java.sql.Timestamp.from(event.ts()), "limit", CONTEXT_SIZE);
        String base = "SELECT " + EventRows.COLUMNS + " FROM event e WHERE e.host_id = :host "
                + "AND e.scenario = :scenario AND e.event_uid <> :uid AND ";
        List<EventView> before = new ArrayList<>(jdbc.query(base
                + "(e.ts, e.event_uid) < (:ts, :uid) ORDER BY e.ts DESC, e.event_uid DESC LIMIT :limit",
                params, EventRows.MAPPER));
        Collections.reverse(before);
        List<EventView> after = jdbc.query(base
                + "(e.ts, e.event_uid) > (:ts, :uid) ORDER BY e.ts, e.event_uid LIMIT :limit", params, EventRows.MAPPER);
        return new EventContext(before, event, after);
    }

    public List<PredictionView> predictions(String uid) {
        return jdbc.query("SELECT model_id, score_raw, score_norm, is_anomaly, score_source FROM prediction "
                        + "WHERE event_uid = :uid ORDER BY created_at, model_id", Map.of("uid", uid),
                (rs, i) -> new PredictionView(rs.getString(1), (Double) rs.getObject(2), rs.getDouble(3),
                        rs.getBoolean(4), rs.getString(5)));
    }

    public List<CandidateView> candidates(String uid) {
        return jdbc.query("SELECT c.rank, c.technique_id, t.name, t.tactic, c.confidence, c.source, t.url "
                        + "FROM attack_candidate c LEFT JOIN attack_technique t ON t.technique_id = c.technique_id "
                        + "WHERE c.event_uid = :uid ORDER BY c.rank", Map.of("uid", uid),
                (rs, i) -> new CandidateView(rs.getInt(1), rs.getString(2), rs.getString(3), rs.getString(4),
                        rs.getString(5), rs.getString(6), rs.getString(7)));
    }
}
