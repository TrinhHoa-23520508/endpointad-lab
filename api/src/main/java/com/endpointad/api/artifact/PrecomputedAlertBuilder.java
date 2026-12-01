package com.endpointad.api.artifact;

import com.endpointad.api.alert.AlertSummary;
import com.endpointad.api.alertengine.AlertGrouper;
import com.endpointad.api.alertengine.Severity;
import com.endpointad.api.alertengine.SeverityClassifier;
import com.endpointad.api.common.JsonColumns;
import com.endpointad.api.settings.AppSettings;
import com.fasterxml.jackson.databind.JsonNode;
import java.sql.Array;
import java.sql.Timestamp;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.jdbc.core.ConnectionCallback;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowCallbackHandler;
import org.springframework.stereotype.Component;

/**
 * Tạo cảnh báo cho T1/T2/T3 từ bất thường tính sẵn (FR-ING-005): gom theo host trong khoảng gom,
 * mức độ theo margin + biên trong app_setting, nâng mức theo technique. Dùng chung lớp thuần alertengine.
 */
@Component
class PrecomputedAlertBuilder {

    private static final Logger log = LoggerFactory.getLogger(PrecomputedAlertBuilder.class);
    private static final String ENSEMBLE = "ensemble";
    private static final double DEFAULT_TAU = 0.5;

    private final JdbcTemplate jdbc;
    private final JsonColumns json;

    PrecomputedAlertBuilder(JdbcTemplate jdbc, JsonColumns json) {
        this.jdbc = jdbc;
        this.json = json;
    }

    int build(long importId, String scenario, String track, AppSettings settings) {
        double tau = tauEns(importId, track);
        Map<String, Double> weights = weights(importId, track);
        Map<String, List<AlertSummary.Technique>> techniques = techniques(importId, scenario);
        Map<String, String> topModels = topModels(importId, scenario, weights);
        List<AlertGrouper.Anomaly> anomalies = jdbc.query("SELECT event_uid, host_id, ts, ensemble, label_source "
                        + "FROM event WHERE import_id = ? AND scenario = ? AND is_anomaly AND ensemble IS NOT NULL",
                (rs, i) -> new AlertGrouper.Anomaly(rs.getString(1), rs.getString(2), rs.getTimestamp(3).toInstant(),
                        rs.getDouble(4), topModels.get(rs.getString(1)),
                        techniques.getOrDefault(rs.getString(1), List.of()),
                        rs.getString(5) != null && rs.getString(5).startsWith("injected")),
                importId, scenario);
        List<AlertGrouper.Group> groups = AlertGrouper.group(anomalies, settings.groupingWindow());
        insertAlerts(importId, scenario, groups, tau, settings);
        return groups.size();
    }

    private void insertAlerts(long importId, String scenario, List<AlertGrouper.Group> groups, double tau,
                              AppSettings settings) {
        List<Object[]> alertRows = new ArrayList<>();
        List<String> memberUids = new ArrayList<>();
        List<String> memberAlertIds = new ArrayList<>();
        for (AlertGrouper.Group g : groups) {
            UUID id = UUID.randomUUID();
            List<AlertSummary.Technique> merged = g.techniques();
            Severity severity = SeverityClassifier.classifyAlert(g.maxMember().score(), tau, settings.boundaries(),
                    merged);
            alertRows.add(new Object[] {id, scenario, g.hostId(), Timestamp.from(g.firstTs()),
                Timestamp.from(g.lastTs()), g.members().size(), g.maxMember().score(), g.maxMember().eventUid(),
                severity.name(), g.maxMember().topModel(), g.injected(), json.write(merged), importId});
            for (AlertGrouper.Anomaly a : g.members()) {
                memberUids.add(a.eventUid());
                memberAlertIds.add(id.toString());
            }
        }
        jdbc.batchUpdate("INSERT INTO alert (id, scenario, host_id, first_ts, last_ts, event_count, max_score, "
                + "max_event_uid, severity, status, score_source, top_model, injected, techniques, import_id) "
                + "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'NEW', 'PRECOMPUTED', ?, ?, ?::jsonb, ?)", alertRows);
        linkEvents(memberUids, memberAlertIds);
    }

    private void linkEvents(List<String> uids, List<String> alertIds) {
        if (uids.isEmpty()) {
            return;
        }
        jdbc.execute((ConnectionCallback<Integer>) con -> {
            Array uidArray = con.createArrayOf("varchar", uids.toArray());
            Array idArray = con.createArrayOf("varchar", alertIds.toArray());
            try (var ps = con.prepareStatement("UPDATE event e SET alert_id = v.alert_id::uuid FROM "
                    + "unnest(?::varchar[], ?::varchar[]) AS v(uid, alert_id) WHERE e.event_uid = v.uid")) {
                ps.setArray(1, uidArray);
                ps.setArray(2, idArray);
                return ps.executeUpdate();
            }
        });
    }

    private double tauEns(long importId, String track) {
        List<Double> taus = jdbc.query("SELECT tau FROM model_registry WHERE import_id = ? AND track = ? "
                + "AND model_id = ? AND tau IS NOT NULL", (rs, i) -> rs.getDouble(1), importId, track, ENSEMBLE);
        if (taus.isEmpty()) {
            log.warn("No ensemble tau for track {} in import {}; using {}", track, importId, DEFAULT_TAU);
            return DEFAULT_TAU;
        }
        return taus.get(0);
    }

    private Map<String, Double> weights(long importId, String track) {
        Map<String, Double> weights = new HashMap<>();
        jdbc.query("SELECT weights::text FROM model_registry WHERE import_id = ? AND track = ? AND model_id = ?",
                (RowCallbackHandler) rs -> {
                    JsonNode node = json.parse(rs.getString(1));
                    if (node != null) {
                        node.fields().forEachRemaining(e -> weights.put(e.getKey(), e.getValue().asDouble()));
                    }
                }, importId, track, ENSEMBLE);
        return weights;
    }

    /** Mô hình đóng góp lớn nhất = argmax w_i · score_norm_i (thiếu trọng số → coi w = 1). */
    private Map<String, String> topModels(long importId, String scenario, Map<String, Double> weights) {
        Map<String, String> best = new HashMap<>();
        Map<String, Double> bestValue = new HashMap<>();
        jdbc.query("SELECT p.event_uid, p.model_id, p.score_norm FROM prediction p JOIN event e "
                        + "ON e.event_uid = p.event_uid WHERE e.import_id = ? AND e.scenario = ? AND e.is_anomaly "
                        + "AND p.model_id <> ?", (RowCallbackHandler) rs -> {
                    double contribution = weights.getOrDefault(rs.getString(2), weights.isEmpty() ? 1.0 : 0.0)
                            * rs.getDouble(3);
                    String uid = rs.getString(1);
                    if (!bestValue.containsKey(uid) || contribution > bestValue.get(uid)) {
                        bestValue.put(uid, contribution);
                        best.put(uid, rs.getString(2));
                    }
                }, importId, scenario, ENSEMBLE);
        return best;
    }

    private Map<String, List<AlertSummary.Technique>> techniques(long importId, String scenario) {
        Map<String, List<AlertSummary.Technique>> byEvent = new HashMap<>();
        jdbc.query("SELECT c.event_uid, c.technique_id, t.name, t.tactic, c.confidence, c.source, t.url "
                        + "FROM attack_candidate c JOIN event e ON e.event_uid = c.event_uid "
                        + "LEFT JOIN attack_technique t ON t.technique_id = c.technique_id "
                        + "WHERE e.import_id = ? AND e.scenario = ? AND e.is_anomaly ORDER BY c.event_uid, c.rank",
                (RowCallbackHandler) rs -> byEvent.computeIfAbsent(rs.getString(1), k -> new ArrayList<>())
                        .add(new AlertSummary.Technique(rs.getString(2), rs.getString(3), rs.getString(4),
                                rs.getString(5), rs.getString(6), rs.getString(7))),
                importId, scenario);
        return byEvent;
    }
}
