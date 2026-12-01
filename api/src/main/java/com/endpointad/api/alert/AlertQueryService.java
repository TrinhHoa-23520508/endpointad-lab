package com.endpointad.api.alert;

import com.endpointad.api.artifact.ActiveArtifact;
import com.endpointad.api.common.ApiException;
import com.endpointad.api.common.JsonColumns;
import com.endpointad.api.common.PageRequestParams;
import com.endpointad.api.common.PageResponse;
import com.endpointad.api.common.Scenario;
import com.endpointad.api.common.SqlWhere;
import com.endpointad.api.event.EventRows;
import com.endpointad.api.event.EventView;
import com.fasterxml.jackson.annotation.JsonUnwrapped;
import com.fasterxml.jackson.databind.JsonNode;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.jdbc.core.RowCallbackHandler;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Service;

/** Đọc cảnh báo: danh sách (FR-ALT-001), chi tiết (FR-ALT-002), nguồn cho xuất CSV (FR-ALT-004). */
@Service
public class AlertQueryService {

    public static final int MAX_DETAIL_EVENTS = 500;
    public static final double LOW_FAITHFULNESS = 0.6;
    public static final Map<String, String> SORTS = Map.of(
            "lastTs", "a.last_ts", "firstTs", "a.first_ts", "maxScore", "a.max_score", "eventCount", "a.event_count");

    /** Điểm từng mô hình của một sự kiện. */
    public record ModelScores(String eventUid, Map<String, Double> scores) {}

    /** Một đóng góp SHAP. */
    public record ShapItem(String feature, String labelVi, Double value, double contribution) {}

    /** Diễn giải LLM mới nhất (đã lưu). */
    public record LlmView(String summary, JsonNode reasons, JsonNode suggestedActions, JsonNode citedFeatures,
                          Double faithfulness, boolean lowFaithfulness, String promptVersion, String llmModel,
                          boolean cached, Instant createdAt) {}

    /** Một dòng lịch sử trạng thái. */
    public record HistoryItem(Instant ts, String actor, String from, String to, String note) {}

    /** AlertSummary + phần chi tiết. */
    public record AlertDetail(@JsonUnwrapped AlertSummary summary, List<EventView> events,
                              List<ModelScores> modelScores, List<ShapItem> shapTop5, String explanationStatus,
                              LlmView llm, List<HistoryItem> history, Double tauEns) {}

    private final NamedParameterJdbcTemplate jdbc;
    private final AlertRows rows;
    private final JsonColumns json;
    private final ActiveArtifact artifact;

    public AlertQueryService(NamedParameterJdbcTemplate jdbc, AlertRows rows, JsonColumns json,
                             ActiveArtifact artifact) {
        this.jdbc = jdbc;
        this.rows = rows;
        this.json = json;
        this.artifact = artifact;
    }

    public PageResponse<AlertSummary> list(AlertFilter filter, PageRequestParams paging) {
        SqlWhere where = filter.toWhere();
        long total = count(filter);
        where.param("limit", paging.size()).param("offset", paging.offset());
        List<AlertSummary> content = jdbc.query("SELECT " + AlertRows.COLUMNS + " FROM alert a" + where.sql()
                + " ORDER BY " + paging.orderBy() + ", a.id LIMIT :limit OFFSET :offset", where.params(), rows.mapper());
        return PageResponse.of(content, paging, total);
    }

    public long count(AlertFilter filter) {
        SqlWhere where = filter.toWhere();
        Long total = jdbc.queryForObject("SELECT count(*) FROM alert a" + where.sql(), where.params(), Long.class);
        return total == null ? 0 : total;
    }

    public void forEach(AlertFilter filter, String orderBy, java.util.function.Consumer<AlertSummary> consumer) {
        SqlWhere where = filter.toWhere();
        var mapper = rows.mapper();
        jdbc.query("SELECT " + AlertRows.COLUMNS + " FROM alert a" + where.sql() + " ORDER BY " + orderBy,
                where.params(), (RowCallbackHandler) rs -> consumer.accept(mapper.mapRow(rs, 0)));
    }

    public AlertSummary summary(UUID id) {
        return jdbc.query("SELECT " + AlertRows.COLUMNS + " FROM alert a WHERE a.id = :id", Map.of("id", id),
                rows.mapper()).stream().findFirst().orElseThrow(() -> ApiException.notFound("cảnh báo"));
    }

    public AlertDetail detail(UUID id) {
        AlertSummary summary = summary(id);
        Map<String, Object> params = Map.of("alertId", id, "limit", MAX_DETAIL_EVENTS);
        List<EventView> events = jdbc.query("SELECT " + EventRows.COLUMNS + " FROM event e WHERE "
                + AlertRows.EVENT_IN_ALERT_PARAM + " ORDER BY e.ts, e.event_uid LIMIT :limit", params, EventRows.MAPPER);
        String maxEventUid = maxEventUid(id, events);
        List<ShapItem> shap = shapTop5(maxEventUid);
        return new AlertDetail(summary, events, modelScores(params), shap, shap.isEmpty() ? "N/A" : "OK",
                latestLlm(id), history(id), tauEns(summary, maxEventUid));
    }

    private String maxEventUid(UUID id, List<EventView> events) {
        String stored = jdbc.queryForObject("SELECT max_event_uid FROM alert WHERE id = :id", Map.of("id", id),
                String.class);
        if (stored != null) {
            return stored;
        }
        return events.stream().filter(e -> e.ensemble() != null)
                .max(java.util.Comparator.comparingDouble(EventView::ensemble)).map(EventView::eventUid).orElse(null);
    }

    private List<ModelScores> modelScores(Map<String, Object> params) {
        Map<String, Map<String, Double>> byEvent = new LinkedHashMap<>();
        jdbc.query("SELECT p.event_uid, p.model_id, p.score_norm FROM prediction p JOIN event e "
                + "ON e.event_uid = p.event_uid WHERE " + AlertRows.EVENT_IN_ALERT_PARAM
                + " ORDER BY e.ts, p.event_uid, p.created_at, p.id", params, (RowCallbackHandler) rs ->
                byEvent.computeIfAbsent(rs.getString(1), k -> new LinkedHashMap<>())
                        .put(rs.getString(2), rs.getDouble(3)));
        return byEvent.entrySet().stream().map(e -> new ModelScores(e.getKey(), e.getValue())).toList();
    }

    private List<ShapItem> shapTop5(String eventUid) {
        if (eventUid == null) {
            return List.of();
        }
        return jdbc.query("SELECT feature, label_vi, value, contribution FROM shap_value WHERE event_uid = :uid "
                        + "ORDER BY rank LIMIT 5", Map.of("uid", eventUid),
                (rs, i) -> new ShapItem(rs.getString(1), rs.getString(2), (Double) rs.getObject(3), rs.getDouble(4)));
    }

    private LlmView latestLlm(UUID id) {
        return jdbc.query("SELECT llm_text::text, faithfulness, prompt_version, llm_model, created_at FROM explanation "
                + "WHERE alert_id = :id ORDER BY created_at DESC, id DESC LIMIT 1", Map.of("id", id),
                this::mapLlm).stream().findFirst().orElse(null);
    }

    private LlmView mapLlm(ResultSet rs, int row) throws SQLException {
        JsonNode text = json.parse(rs.getString(1));
        Double faithfulness = (Double) rs.getObject(2);
        return new LlmView(text.path("summary").asText(null), text.path("reasons"),
                text.path("suggested_actions"), text.path("cited_features"), faithfulness,
                faithfulness != null && faithfulness < LOW_FAITHFULNESS, rs.getString(3), rs.getString(4), true,
                rs.getTimestamp(5).toInstant());
    }

    private List<HistoryItem> history(UUID id) {
        return jdbc.query("SELECT ts, actor, from_status, to_status, note FROM alert_status_history "
                        + "WHERE alert_id = :id ORDER BY ts, id", Map.of("id", id),
                (rs, i) -> new HistoryItem(rs.getTimestamp(1).toInstant(), rs.getString(2), rs.getString(3),
                        rs.getString(4), rs.getString(5)));
    }

    private Double tauEns(AlertSummary summary, String maxEventUid) {
        String track = maxEventUid == null ? null : jdbc.query("SELECT track FROM event WHERE event_uid = :uid",
                Map.of("uid", maxEventUid), (rs, i) -> rs.getString(1)).stream().findFirst().orElse(null);
        if (track == null) {
            track = Scenario.ARTIFACT_TRACKS.get(summary.scenario());
        }
        if (track == null) {
            return null;
        }
        var tau = artifact.tauEns(track);
        return tau.isPresent() ? tau.getAsDouble() : null;
    }
}
